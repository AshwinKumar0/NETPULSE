import asyncio

import pytest

from netpulse import investigation as inv
from netpulse import noc, watch


def alert(ip="192.0.2.1", issue="HTTPS connection failed", **kw):
    return {
        "ip": ip,
        "ts": 100000,
        "issue": issue,
        "event": issue,
        "active": issue,
        "adapter": "LAN",
        **kw,
    }


def test_comparable_sites_only():
    points = {
        "a": alert(),
        "b": alert("192.0.2.2"),
        "c": alert("192.0.2.1"),
        "vpn": alert("192.0.2.3", adapter="VPN"),
        "v6": alert("2001:db8::1"),
        "old": alert("192.0.2.4", ts=1000),
    }
    diagnosis = inv.explain("a", points)
    assert diagnosis["matching"] == ["b"]
    assert diagnosis["owner"] == "Network IT"
    points["b"] = alert("192.0.2.2", issue="", status=200)
    assert inv.explain("a", points)["clear"] == ["b"]
    assert inv.explain("a", points)["owner"] == "Service owner"
    points["b"]["unknown"] = True
    assert inv.explain("a", points)["confidence"] == "Low"


def test_gateway_once_and_no_repeat(monkeypatch):
    calls = []

    async def ping(ip, collect, count):
        calls.append(ip)
        for _ in range(count):
            collect("icmp", "timeout", reason="no_reply")

    monkeypatch.setattr(inv.probes, "ping", ping)
    monkeypatch.setattr(inv.local_check, "snapshot", lambda: {"devices": {}})
    monkeypatch.setattr(
        inv.local_check,
        "best",
        lambda *args: {"gateway": "192.0.2.254", "adapter": "LAN"},
    )
    points = {"a": alert(), "b": alert("192.0.2.2")}
    result = asyncio.run(inv.investigate(points))
    assert result["a"]["confidence"] == "Low"
    assert result["b"]["owner"] == "Local IT"
    for q in points.values():
        q.pop("event")
    assert not asyncio.run(inv.investigate(points))
    assert calls == ["192.0.2.254"]


@pytest.mark.parametrize(
    ("issue", "text"),
    [
        ("Certificate check failed", "Certificate"),
        ("Server error", "server error"),
        ("Missing ping replies", "Ping replies"),
    ],
)
def test_special_cases(issue, text):
    assert text in inv.explain("a", {"a": alert(issue=issue)})["title"]


def test_timing_evidence():
    assert "TLS handshake" in inv.phase({"tcp": 5, "tls": 60, "first": 70})
    assert not inv.phase({"tcp": 4, "first": 5})


def test_dns_incident_reopens_after_recovery(tmp_path, monkeypatch):
    path = tmp_path / "monitoring.sqlite"
    stamp = 20 * watch.WEEK
    monkeypatch.setattr(watch, "now", lambda: stamp)

    async def fake(host):
        return {"failure": "DNS lookup failed"} if failed else {"status": 200}

    monkeypatch.setattr(watch, "check", fake)
    w = watch.Watch(path)
    for failed in [True, True, True, False, False, True, True]:
        stamp += 60000
        asyncio.run(w.cycle())
    w.db.close()
    w = watch.Watch(path)
    data = w.overview()
    assert len(data["timeline"]) == 4
    assert all(row["count"] == 2 for row in data["recurring"])
    assert data["timeline"][0]["investigation"]["matching"] == ["example.org"]
    assert "Several names" in noc.management(data)
    stamp += 8 * noc.DAY
    assert not w.overview()["recurring"]
    w.db.close()
