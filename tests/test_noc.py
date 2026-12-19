import asyncio

import pytest

from netpulse import noc, watch


def sample(i, **kw):
    return {"ts": i * 60000, "status": 200, "web": 40, **kw}


def test_health_known_only_and_http_access():
    rows = [sample(1), sample(2, status=301), sample(3, unknown=True)]
    assert noc.summarize("a", rows, 180000, False)["score"] is None
    rows.extend([sample(4, status=403), sample(5, issue="Slow HTTPS")])
    s = noc.summarize("a", rows, 300000, False)
    assert (
        s["clean"] == 2 and s["known"] == 4 and s["score"] == 50 and s["unknown"] == 1
    )


def test_timing_unknown_is_known_but_not_clean():
    rows = [sample(1), sample(2), sample(3, issue=None, timing_unknown=True)]
    s = noc.summarize("a", rows, 180000, False)
    assert s["known"] == 3 and s["clean"] == 2 and s["score"] == 66.7


def test_coverage_gap_is_not_recovery():
    rows = [
        sample(1, active="Slow DNS", event="Slow DNS"),
        sample(6),
        sample(7, active="Slow ping"),
        sample(8, event="Recovered · Slow ping"),
    ]
    s = noc.summarize("a", rows, 480000, False)
    assert [i["state"] for i in s["incidents"]] == ["Coverage ended", "Recovered"]
    assert s["incidents"][1]["end"] == 480000


def test_targets_survive_restart(tmp_path):
    path = tmp_path / "monitoring.sqlite"
    w = watch.Watch(path)
    assert w.targets() == ["example.com", "example.org"]
    for i in range(4):
        w.configure("add", f"test{i}.example")
    with pytest.raises(ValueError):
        w.configure("add", "fifth.example")
    w.change(host="new.example", reference="example.org")
    w.configure("notify", "off")
    w.db.close()
    w = watch.Watch(path)
    assert not w.notifications and len(w.targets()) == 6
    w.configure("remove", "example.org")
    assert "example.org" not in w.targets()
    w.db.close()


def test_windows_events_and_fleet_weights(monkeypatch):
    notices = []
    clock = 10 * watch.WEEK
    monkeypatch.setattr(watch, "now", lambda: clock)
    w = watch.Watch(":memory:", notify=lambda *args: notices.append(args))
    for i in range(6):
        clock += watch.MINUTE
        if i < 3:
            w.record(
                {"status": 200, "adapter": "LAN", "ip": "192.0.2.1"}, "example.org"
            )
            w.record({"failure": "DNS lookup failed"})
        else:
            w.record({"status": 200, "adapter": "LAN", "ip": "192.0.2.1"})
    assert notices == [
        ("example.com", "DNS lookup failed"),
        ("example.com", "Recovered · DNS lookup failed"),
    ]
    report = w.overview()
    assert report["score"] == 75 and report["open"] == 0
    assert len(report["timeline"]) == 1
    assert w.view(1, "example.org")["count"] == 3
    assert "Recovered" in noc.management(report)
    report["sites"][0]["host"] = "<script>"
    assert "<script>" not in noc.management(report)
    w.db.close()


def test_isolation_and_bounded_concurrency(monkeypatch):
    active = peak = 0

    async def check(host):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        if host == "example.org":
            raise OSError
        return {"status": 200}

    monkeypatch.setattr(watch, "check", check)
    w = watch.Watch(":memory:")
    w.configure("add", "third.example")
    w.wake.clear()
    asyncio.run(w.cycle())
    assert peak == 2
    assert w.view(1, "example.org")["last"]["unknown"]
    assert w.view(1, "third.example")["last"]["status"] == 200
    w.db.close()


def test_recent_trace_keeps_missing_minutes():
    rows = [
        sample(1, web=33),
        sample(4, web=47),
        sample(6, web=None),
        sample(33, web=100),
    ]
    trend = noc.summarize("demo", rows, 33 * 60000, False)["trend"]
    assert len(trend) == 30
    assert trend[:3] == [47, None, None]
    assert trend[-1] == 100
