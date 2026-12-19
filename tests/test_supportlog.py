"""Bounded application log: redaction, rotation, levels, API."""

import gzip

from test_quick import client, fixture

from netpulse import supportlog


def test_events_are_redacted_and_leveled(tmp_path):
    supportlog.configure(tmp_path, level="WARNING", max_bytes=100_000)
    log = tmp_path / "logs" / "app.log"
    supportlog.event("info", "hidden_at_warning", run_id="abc")
    supportlog.event(
        "error",
        "visible",
        run_id="abc",
        detail="x-netpulse=deadbeefcafe https://user:hunter2@example.test/",
    )
    text = log.read_text(encoding="utf8")
    assert "hidden_at_warning" not in text
    assert "visible" in text
    assert "deadbeefcafe" not in text and "hunter2" not in text
    assert "[redacted]" in text
    assert supportlog.level_name() == "WARNING"
    supportlog.configure(tmp_path, level="INFO")


def test_rotation_compresses(tmp_path):
    supportlog.configure(tmp_path, level="INFO", max_bytes=600, backup_count=2)
    for i in range(40):
        supportlog.event("info", "filler", seq=i, padding="x" * 60)
    rotated = sorted((tmp_path / "logs").glob("app.log.*.gz"))
    assert rotated, "expected at least one compressed rotation"
    with gzip.open(rotated[0], "rt", encoding="utf8") as handle:
        assert "filler" in handle.read()
    assert (tmp_path / "logs" / "app.log").stat().st_size < 5000
    supportlog.configure(tmp_path, level="INFO")


def test_logs_endpoint_needs_token(tmp_path):
    from fastapi.testclient import TestClient

    from netpulse.api import application

    app = application(tmp_path / "history.sqlite", "http://testserver", "secret", fixture)
    with TestClient(app) as session:
        assert session.get("/api/v1/logs").status_code == 403
        session.headers["x-netpulse"] = "secret"
        data = session.get("/api/v1/logs?lines=5").json()
        assert data["level"] in ("INFO", "WARNING", "DEBUG", "ERROR")
        assert any("application_started" in line for line in data["lines"])
    supportlog.configure(tmp_path, level="INFO")


def test_client_fixture_still_works(tmp_path):
    # Guard against configure() handler leaks breaking later suites.
    with client(tmp_path, fixture) as c:
        assert c.get("/api/v1/logs").status_code == 200
