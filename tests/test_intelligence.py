import asyncio
import itertools
import socket

import pytest
from test_quick import base, client, fixture

from netpulse import database, probes
from netpulse.database import open_database


def add(
    db,
    value,
    adapter="Ethernet",
    address="192.0.2.7",
    mode="standard",
    hostname="example.test",
    state="complete",
    status=200,
):
    key = db.create(hostname, {"mode": mode})
    db.append(
        key,
        "https",
        "observed",
        ip=address,
        family=4,
        adapter=adapter,
        ttfb_us=value,
        tcp_ready_us=1000,
        tls_us=2000,
        status=status,
        request="HEAD /",
        proxy="direct",
        tls_verified=True,
    )
    db.finish(key, state)
    return db.get(key)


def test_snapshot_is_matched_and_immutable(tmp_path, monkeypatch):
    tick = itertools.count(1_800_000_000_000, 1000)
    monkeypatch.setattr(database, "now", lambda: next(tick))
    path = tmp_path / "history.sqlite"
    with open_database(path) as db:
        for val in [20, 22, 21]:
            add(db, val * 1000)
        add(db, 70000, adapter="Wi-Fi")
        add(db, 80000, address="192.0.2.8")
        add(db, 90000, mode="quick")
        add(db, 100000, hostname="another.test")
        add(db, 110000, state="cancelled")
        add(db, 120000, status=503)
        latest = add(db, 30000)
        comp = latest["context"]["comparisons"][0]
        assert comp["metrics"]["ttfb_us"] == {
            "current": 30000,
            "median": 21000,
            "mad": 1000,
            "count": 3,
            "delta": 9000,
        }
        assert not any(r["verdict"] == "bad" for r in latest["finding"])
        add(db, 100)
        with db.db:
            db.db.execute("DELETE FROM run WHERE id!=?", (latest["id"],))
    with open_database(path) as db:
        assert db.get(latest["id"]) == latest


def test_old_and_sparse(tmp_path, monkeypatch):
    with open_database(tmp_path / "s.db") as db:
        add(db, 5000)
        future = database.now() + 31 * 86400000
        monkeypatch.setattr(database, "now", lambda: future)
        assert not add(db, 8000)["context"]["comparisons"][0]["samples"]
        assert not add(db, 3000, adapter=None)["context"]["comparisons"][0]["metrics"]


@pytest.mark.parametrize(
    "mode,ref",
    [
        ("quick", "example.org"),
        ("deep", "EXAMPLE.COM."),
        ("standard", "https://example.org"),
    ],
)
def test_reference_validation(tmp_path, mode, ref):
    with client(tmp_path, fixture) as c:
        assert (
            c.post(
                base, json={"hostname": "example.com", "mode": mode, "reference": ref}
            ).status_code
            == 422
        )


@pytest.mark.parametrize(
    "reference,adapter,confidence",
    [
        ("192.0.2.7", "Ethernet", "low"),
        ("192.0.2.8", "Ethernet", "medium"),
        ("192.0.2.8", "Wi-Fi", "low"),
    ],
)
def test_reference_evidence(tmp_path, reference, adapter, confidence):
    with open_database(tmp_path / "s.db") as db:
        key = db.create("example.test", {"mode": "deep", "reference": "other.test"})
        db.append(
            key,
            "https",
            "observed",
            ip="192.0.2.7",
            family=4,
            adapter="Ethernet",
            status=502,
        )
        db.append(
            key,
            "reference_https",
            "observed",
            ip=reference,
            family=4,
            adapter=adapter,
            status=200,
            request="HEAD /",
            proxy="direct",
            tls_verified=True,
        )
        db.finish(key, "complete")
        report = db.get(key)
        finding = next(f for f in report["finding"] if f["scope"] == "Reference")
        assert finding["confidence"] == confidence
        assert (
            len(
                [
                    r
                    for r in report["finding_evidence"]
                    if r["finding_id"] == finding["id"]
                ]
            )
            == 2
        )


@pytest.mark.parametrize(
    "mode,reason,expected",
    [
        ("standard", "request_timeout", 2),
        ("quick", "connection_failed", 1),
        ("deep", "certificate_validation", 1),
        ("deep", "tls_negotiation", 2),
    ],
)
def test_retries(monkeypatch, mode, reason, expected):
    events = []

    async def fake(host, ip, adapters, emit):
        if events:
            emit("https", "observed", status=200)
        else:
            emit("https", "error", reason=reason)

    monkeypatch.setattr(probes, "https", fake)
    asyncio.run(
        probes.check_web(
            "test.invalid",
            "192.0.2.1",
            {"mode": mode, "adapters": []},
            lambda m, o, **kw: events.append(m),
            False,
        )
    )
    assert events == ["https", "https_retry"][:expected]


def test_dns_recovery_and_confirmation(tmp_path, monkeypatch):
    calls = []

    def lookup(host, *args, **kwargs):
        calls.append(host)
        if len(calls) == 1:
            raise socket.gaierror()
        return [(socket.AF_INET, 1, 6, "", ("192.0.2.7", 443))]

    async def ping(ip, emit, count):
        emit("icmp", "observed")

    async def command(*args, **kwargs):
        return 0, "200|0.1|0.2|0.3|0.4|192.0.2.4"

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    monkeypatch.setattr(probes, "ping", ping)
    monkeypatch.setattr(probes, "command", command)
    with open_database(tmp_path / "s.db") as db:
        key = db.create("test.invalid", {"mode": "standard"})
        asyncio.run(
            probes.endpoints(
                "test.invalid",
                {"mode": "standard", "adapters": []},
                lambda *a, **kw: db.append(key, *a, **kw),
                database.MODES["standard"],
            )
        )
        db.finish(key, "complete")
        assert len(calls) == 2
        findings = db.get(key)["finding"]
        assert any("recovered" in f["explanation"] for f in findings)
        assert not any(f["scope"] == "Name resolution" for f in findings)


def test_failed_confirmation_recovers(tmp_path):
    with open_database(tmp_path / "s.db") as db:
        key = db.create("example.test", {"mode": "standard"})
        db.append(
            key, "https", "timeout", ip="192.0.2.1", family=4, reason="request_timeout"
        )
        db.append(key, "https_retry", "observed", ip="192.0.2.1", family=4, status=200)
        db.finish(key, "complete")
        run = db.get(key)
        assert any(f["scope"] == "HTTPS confirmation" for f in run["finding"])
        assert not any(f["verdict"] == "bad" for f in run["finding"])
        assert not run["context"]["comparisons"][0]["samples"]


def test_address_family_scope(tmp_path):
    with open_database(tmp_path / "s.db") as db:
        key = db.create("example.test", {"mode": "standard"})
        db.append(
            key,
            "https",
            "observed",
            ip="192.0.2.1",
            family=4,
            status=200,
            request="HEAD /",
            proxy="direct",
            tls_verified=True,
        )
        db.append(
            key,
            "https",
            "error",
            ip="2001:db8::1",
            family=6,
            reason="connection_failed",
        )
        db.finish(key, "complete")
        run = db.get(key)
        finding = next(f for f in run["finding"] if f["scope"] == "Address families")
        assert "IPv6 failed while IPv4 succeeded" in finding["explanation"]
