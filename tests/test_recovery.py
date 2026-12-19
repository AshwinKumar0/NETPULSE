"""Corruption recovery, finalization failure, and retention tests."""

import hashlib
import sqlite3
import time
from contextlib import closing

import pytest
from test_quick import base, client, fixture

from netpulse import watch
from netpulse.database import Store, open_database


def test_corrupt_history_is_preserved_and_actionable(tmp_path):
    path = tmp_path / "history.sqlite"
    path.write_bytes(b"NOT-A-DATABASE-production-seed")
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(RuntimeError, match="damaged or locked"):
        with open_database(path):
            pass
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before


def test_unknown_schema_version_is_refused(tmp_path):
    path = tmp_path / "history.sqlite"
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.execute("PRAGMA user_version=2")
    with pytest.raises(RuntimeError, match="Unknown database version"):
        with open_database(path):
            pass


def test_corrupt_monitoring_store_is_quarantined(tmp_path):
    path = tmp_path / "monitoring.sqlite"
    payload = b"junkjunkjunk-not-sqlite"
    path.write_bytes(payload)
    w = watch.Watch(path, False)
    assert w.recovered is True
    assert w.targets() == ["example.com", "example.org"]
    quarantined = list(tmp_path.glob("monitoring.sqlite.corrupt-*"))
    assert len(quarantined) == 1 and quarantined[0].read_bytes() == payload
    assert w.view(1)["monitor_recovered"] is True
    w.db.close()


def test_empty_monitoring_singletons_get_defaults(tmp_path):
    path = tmp_path / "monitoring.sqlite"
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.executescript(
                "CREATE TABLE config(host TEXT,paused INTEGER);"
                "CREATE TABLE fleet(host TEXT PRIMARY KEY,kind TEXT);"
                "CREATE TABLE preferences(notify INTEGER,site_limit INTEGER NOT NULL DEFAULT 6);"
                "CREATE TABLE samples(host TEXT,ts INTEGER,data TEXT,PRIMARY KEY(host,ts));"
            )
    w = watch.Watch(path, False)
    assert w.host == "example.com" and w.notifications
    w.db.close()


def test_malformed_samples_are_skipped(tmp_path):
    path = tmp_path / "monitoring.sqlite"
    w = watch.Watch(path, False)
    with w.db:
        w.db.execute(
            "INSERT INTO samples VALUES ('example.com',?,?)",
            (watch.now(), "not json at all"),
        )
        w.db.execute(
            "INSERT INTO samples VALUES ('example.com',?,?)",
            (watch.now() - 1000, '{"no_ts": true}'),
        )
    assert w.view(1)["count"] == 0
    assert w.overview()["sites"]
    w.db.close()


def _aged_run(db, hostname, age_ms):
    key = db.create(hostname, {"mode": "quick"})
    with db.db:
        db.db.execute(
            "UPDATE run SET started_ms=? WHERE id=?", (watch.now() - age_ms, key)
        )
    db.append(key, "dns", "observed", answers=["192.0.2.1"])
    db.finish(key, "complete")
    return key


def test_retention_preview_backup_and_purge(tmp_path):
    path = tmp_path / "history.sqlite"
    with open_database(path) as db:
        old = _aged_run(db, "old.example", 40 * 86400000)
        recent = _aged_run(db, "recent.example", 1000)
        running = db.create("running.example", {"mode": "quick"})
        cutoff = watch.now() - 30 * 86400000
        preview = db.retention_preview(cutoff)
        assert preview["runs"] == 1 and preview["total_runs"] == 3
        assert preview["observations"] >= 1
        result = db.purge_older_than(cutoff)
        assert result["purged"] == 1 and result["backup"]
        assert db.get(old) is None
        assert db.get(recent)["id"] == recent
        assert db.get(running)["state"] == "running"
        backup = tmp_path / result["backup"]
        with closing(sqlite3.connect(f"file:{backup}?mode=ro", uri=True)) as copy:
            assert copy.execute("PRAGMA quick_check").fetchone()[0] == "ok"
            assert copy.execute(
                "SELECT count(*) FROM run WHERE id=?", (old,)
            ).fetchone()[0] == 1
        # A second purge at the same cutoff is a no-op without a new backup.
        again = db.purge_older_than(cutoff)
        assert again["purged"] == 0 and again["backup"] is None


def test_finalize_failure_falls_back_to_failed(tmp_path, monkeypatch):
    def boom(self, *args, **kwargs):
        raise sqlite3.OperationalError("simulated disk full")

    monkeypatch.setattr(Store, "finish", boom)
    with client(tmp_path, fixture) as c:
        started = c.post(base, json={"hostname": "example.com"})
        assert started.status_code == 202
        path = base + "/" + started.json()["id"]
        report = None
        for _ in range(50):
            report = c.get(path).json()
            if report["state"] != "running":
                break
            time.sleep(0.1)
        assert report["state"] == "failed"
        assert "Finalization failed" in report["end_reason"]
        # The failure fallback leaves the probe usable for the next run.
        assert c.get(base).status_code == 200


def test_retention_api_requires_confirmation(tmp_path):
    with client(tmp_path, fixture) as c:
        run = c.post(base, json={"hostname": "example.com"})
        path = base + "/" + run.json()["id"]
        assert c.get(path + "/report").json()["state"] == "complete"
        preview = c.get("/api/v1/retention/preview?days=3650").json()
        assert preview["runs"] == 0 and preview["total_runs"] == 1
        assert (
            c.post("/api/v1/retention/purge?days=3650").status_code == 422
        )
        assert (
            c.post("/api/v1/retention/purge?days=0&confirm=true").status_code == 422
        )
        result = c.post("/api/v1/retention/purge?days=3650&confirm=true").json()
        assert result["purged"] == 0 and result["backup"] is None
        assert c.get(path).json()["state"] == "complete"
