import asyncio
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from netpulse import watch
from netpulse.api import application


def point(**kw):
    return {
        "ip": "192.0.2.1",
        "adapter": "LAN",
        "status": 200,
        "web": 80,
        "dns": 10,
        "ping": 25,
        "loss": 0,
        **kw,
    }


@pytest.mark.parametrize(
    ("field", "value", "issue"),
    [
        ("web", 350, "Slow HTTPS"),
        ("dns", 120, "Slow DNS"),
        ("ping", 140, "Slow ping"),
        ("loss", 66.7, "Missing ping replies"),
    ],
)
def test_learn_confirm_recover(field, value, issue):
    history = []

    def add(**kw):
        p = point(ts=(len(history) + 1) * watch.MINUTE, **kw)
        watch.decide(p, history)
        history.insert(0, p)
        return p

    for _ in range(8):
        assert not add()["active"]
    assert not add(adapter="VPN", **{field: value})["issue"]
    assert not add(ip="10.1.1.1", **{field: value})["issue"]
    assert not add(**{field: value})["active"]
    assert add(**{field: value})["event"] == issue
    assert "event" not in add(**{field: value})
    assert add(unknown=True)["active"] == issue
    assert add()["active"] == issue
    assert add()["event"] == "Recovered · " + issue
    assert "event" not in add()


def test_adapter_missing_is_timing_unknown_not_clean():
    history = [
        {
            "adapter": "LAN",
            "ip": "192.0.2.1",
            "status": 200,
            "web": 50,
            "issue": "",
        }
        for _ in range(10)
    ]
    p = point(adapter=None, web=9000)
    assert watch.classify(p, history) == ""
    assert p["learned"] == 0 and p["timing_unknown"] is True


def test_monitoring_follows_refused_head(monkeypatch):
    async def lookup(host, emit, method):
        emit(method, "observed", duration=5000)
        return ["192.0.2.1"]

    async def ping(ip, emit, count=3):
        for attempt in range(1, count + 1):
            emit("icmp", "observed", duration=10000, attempt=attempt)

    async def web_request(host, ip, adapters, url, method, limit):
        return "observed", {
            "status": 405,
            "tls_verified": True,
            "adapter": "LAN",
            "duration": 100000,
            "tcp_ready_us": 10000,
            "tls_us": 20000,
            "ttfb_us": 90000,
            "reason": None,
        }, ""

    async def follow(host, ip, adapters, url, first, location, follow):
        assert first["status"] == 405
        follow["steps"].append(
            {
                "method": "GET",
                "hostname": host,
                "ip": ip,
                "outcome": "observed",
                "status": 200,
                "adapter": "LAN",
                "duration": 120000,
                "tcp_ready_us": 10000,
                "tls_us": 20000,
                "ttfb_us": 110000,
                "reason": None,
            }
        )
        follow["final_status"] = 200
        return None

    monkeypatch.setattr(watch.probes, "lookup", lookup)
    monkeypatch.setattr(watch.probes, "ping", ping)
    monkeypatch.setattr(watch.probes, "_web_request", web_request)
    monkeypatch.setattr(watch.probes, "_follow", follow)
    from netpulse import local_check

    monkeypatch.setattr(
        local_check,
        "best",
        lambda ip, devices: {
            "adapter": "LAN",
            "gateway": "192.0.2.254",
            "source": "192.0.2.10",
        },
    )
    p = asyncio.run(watch.check("example.test"))
    assert p["status"] == 200 and "failure" not in p and p["web"] == 120


def test_no_false_recovery_or_stale_confirmation():
    p = {"ts": 1, "failure": "DNS lookup failed"}
    watch.decide(p, [])
    q = {**p, "ts": 4 * watch.MINUTE}
    watch.decide(q, [p])
    assert not q["active"]
    r = {"ts": 5 * watch.MINUTE, "failure": "DNS lookup failed"}
    watch.decide(r, [q, p])
    assert r["active"] == "DNS lookup failed"
    s = {"ts": 6 * watch.MINUTE, "unknown": True}
    watch.decide(s, [r])
    assert s["active"] == r["active"] and "event" not in s


def test_history_ranges_and_configuration(tmp_path, monkeypatch):
    path = tmp_path / "watch.sqlite"
    clock = 10 * watch.WEEK
    monkeypatch.setattr(watch, "now", lambda: clock)
    with closing(watch.Watch(path).db) as db:
        assert db.execute("select count(*) from samples").fetchone()[0] == 0
    w = watch.Watch(path)
    w.record(point())
    clock += watch.WEEK + 1
    w.record(point())
    clock += 2 * 60 * watch.MINUTE
    w.record(point())
    assert w.view(1)["count"] == 1 and w.view(168)["count"] == 2
    assert w.db.execute("select count(*) from samples").fetchone()[0] == 2
    w.change(host="new.example", paused=True)
    assert not w.view(1)["count"]
    w.db.close()
    w = watch.Watch(path)
    assert w.paused and w.host == "new.example"
    w.db.close()


def test_manual_preemption_and_shutdown(tmp_path, monkeypatch):
    async def run():
        started = asyncio.Event()
        stopped = asyncio.Event()

        async def probe(host):
            started.set()
            try:
                await asyncio.sleep(60)
            finally:
                stopped.set()

        monkeypatch.setattr(watch, "check", probe)
        w = watch.Watch(tmp_path / "test.sqlite")
        runner = asyncio.create_task(w.run())
        await asyncio.wait_for(started.wait(), 1)
        w.change(host="example.org", busy=True)
        await asyncio.wait_for(stopped.wait(), 1)
        assert w.view(1)["count"] == 0
        started.clear()
        stopped.clear()
        w.change(busy=False)
        await asyncio.wait_for(started.wait(), 1)
        runner.cancel()
        await asyncio.gather(runner, return_exceptions=True)
        assert stopped.is_set()
        w.db.close()

    asyncio.run(run())


def test_local_api(tmp_path):
    app = application(tmp_path / "history.sqlite", "http://testserver", "secret")
    path = "/api/v1/monitor"
    with TestClient(app) as client:
        assert client.get(path).status_code == 403
        client.headers["x-netpulse"] = "secret"
        assert client.get(path + "?hours=500").status_code == 422
        assert client.post(path + "?paused=true").json()["paused"]
        assert client.get(path).json()["paused"]


def test_manage_sites_and_restart(tmp_path):
    path = tmp_path / "monitors.sqlite"
    w = watch.Watch(path, False)
    w.record(point())
    w.configure("promote", "example.org")
    assert w.targets() == ["example.org", "example.com"]
    assert w.view(1)["reference"] == "example.com"
    w.configure("remove", "example.org")
    assert w.targets() == ["example.com"]
    w.configure("remove", "example.com")
    assert not w.view(1)["fleet"]["sites"]
    w.change(paused=True)
    w.db.close()
    w = watch.Watch(path, False)
    assert w.targets() == [] and w.paused and w.host is None
    w.configure("add", "example.com")
    assert w.host == "example.com" and w.view(1)["count"] == 1
    w.configure("add", "b.test")
    w.configure("add", "a.test")
    w.configure("remove", "example.com")
    assert w.host == "a.test"
    w.configure("promote", "b.test")
    assert w.targets() == ["b.test", "a.test"]
    w.db.close()


def test_site_limits_and_atomic_pair_change(tmp_path):
    path = tmp_path / "monitoring.sqlite"
    w = watch.Watch(path, False)
    for value in ("1", "33", "-2", "2.5"):
        with pytest.raises(ValueError):
            w.configure("limit", value)
    w.configure("limit", "9")
    for i in range(7):
        w.configure("add", f"s{i}.test")
    with pytest.raises(ValueError):
        w.configure("limit", "8")
    w.configure("remove", "example.org")
    w.configure("add", "other.test")
    before = w.targets()
    with pytest.raises(ValueError):
        w.change(host="new.test", reference="ref.test")
    w.db.close()
    w = watch.Watch(path, False)
    assert w.targets() == before and w.site_limit == 9
    w.db.close()


def test_empty_monitor_api(tmp_path):
    app = application(tmp_path / "history.sqlite", "http://testserver", "secret")
    with TestClient(app) as c:
        c.headers["x-netpulse"] = "secret"

        def action(name, value):
            return c.post("/api/v1/targets", params={"action": name, "value": value})

        assert action("promote", "absent.test").status_code == 422
        assert action("limit", "10").is_success
        for host in ["example.com", "example.org"]:
            assert action("remove", host).is_success
        d = c.get("/api/v1/monitor").json()
        assert d["primary"] is None and not d["fleet"]["sites"]
        assert action("add", "new.test").is_success
        assert c.get("/api/v1/monitor").json()["primary"] == "new.test"


def test_existing_single_column_preferences_upgrade(tmp_path):
    path = tmp_path / "monitoring.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            "CREATE TABLE preferences(notify INTEGER); INSERT INTO preferences VALUES (0); CREATE TABLE config(host TEXT, paused INTEGER); INSERT INTO config VALUES ('original.test',1);"
        )
    w = watch.Watch(path, False)
    assert w.targets() == ["original.test"]
    assert not w.notifications and w.paused and w.site_limit == 6
    w.configure("remove", "original.test")
    w.db.close()
    w = watch.Watch(path, False)
    assert not w.targets() and not w.notifications and w.paused
    w.db.close()
