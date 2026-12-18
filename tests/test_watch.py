import asyncio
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
