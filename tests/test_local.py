import asyncio
from collections import Counter

import pytest

from netpulse import local_check as lan
from netpulse import probes
from netpulse import windows_network as win
from netpulse.database import open_database
from netpulse.path_report import escalation

GATE = "192.168.9.1"
DNS = "192.168.9.53"
HOST = "192.0.2.1"
ROUTE = {
    "adapter": "Ethernet",
    "gateway": GATE,
    "family": 4,
    "metric": 25,
    "source": "192.168.9.2",
}
CTX = {
    "mode": "quick",
    "check_local": True,
    "adapters": [
        {"name": "Ethernet", "ips": ["192.168.9.2"], "speed_mbps": 1000, "mtu": 1500}
    ],
}


def snapshot():
    return {
        "devices": {"Ethernet": {"kind": "Ethernet", "dns": [DNS]}},
        "defaults": [dict(ROUTE)],
        "proxy": False,
        "memory": 40,
        "ticks": [50, 150],
        "clock": 1_000_000_000,
        "counters": {
            "Ethernet": dict.fromkeys(
                ("bytes_sent", "bytes_recv", "dropin", "dropout", "errin", "errout"), 0
            )
        },
    }


@pytest.mark.parametrize("ip", ["192.0.2.15", "2001:db8::2", "::1", "fe80::11"])
def test_socket_address(ip):
    addr = win.SocketAddress.from_ip(ip)
    assert addr.text() == ip
    assert addr.text(7) == (ip + "%7" if ip.startswith("fe80") else ip)


def test_combined_metric_and_scope():
    row = win.Route()
    row.index = 7
    row.gateway = win.SocketAddress.from_ip("fe80::11")
    row.prefix.address = win.SocketAddress.from_ip("::")
    row.metric = 12
    route = win.describe(row, {"wifi": {"index": 2, "v6_index": 7, "metric6": 30}})
    assert (route["gateway"], route["metric"], route["adapter"]) == (
        "fe80::11%7",
        42,
        "wifi",
    )


def test_route_preference_per_family():
    choices, ties = lan.default_choices(
        [
            ROUTE,
            dict(ROUTE, adapter="Wi-Fi"),
            dict(ROUTE, metric=50),
            dict(ROUTE, family=6),
        ]
    )
    assert ties == [4] and [r["family"] for r in choices] == [6]


def test_load_and_resets():
    a = snapshot()
    b = snapshot()
    b.update(clock=3_000_000_000, ticks=[51, 153])
    b["counters"]["Ethernet"].update(
        bytes_recv=1_000_000, bytes_sent=500_000, errin=1, dropin=2
    )
    result = lan.usage(a, b)
    assert result["cpu"] == 25 and result["elapsed"] == 2
    assert result["traffic"]["Ethernet"] == {
        "in_mbps": 4,
        "out_mbps": 2,
        "errors": 1,
        "drops": 2,
    }
    assert lan.usage(b, a)["traffic"] == {}
    assert lan.usage(a, a)["cpu"] is None
    a["counters"]["Ethernet"]["bytes_sent"] = 999999
    assert lan.usage(a, b)["traffic"] == {}


@pytest.fixture
def run_local(tmp_path, monkeypatch):
    async def resolve(name, emit, method):
        emit(method, "observed", answers=[HOST])
        return [HOST]

    async def https(host, ip, adapters, emit):
        emit(
            "https",
            "observed",
            adapter="Ethernet",
            status=200,
            request="HEAD /",
            tls_verified=True,
            proxy="direct",
            ttfb_us=34000,
        )

    monkeypatch.setattr(probes, "lookup", resolve)
    monkeypatch.setattr(probes, "https", https)
    monkeypatch.setattr(lan, "snapshot", snapshot)
    monkeypatch.setattr(lan, "best", lambda ip, devices: dict(ROUTE))

    def run(outcome="observed", reason=None):
        async def ping(ip, emit, count):
            for i in range(1, count + 1):
                if ip == GATE:
                    emit(
                        "icmp",
                        outcome,
                        attempt=i,
                        reason=reason,
                        below_ms=1 if outcome == "observed" else None,
                    )
                    if outcome == "unavailable":
                        break
                else:
                    emit("icmp", "observed", attempt=i, duration=12000)

        monkeypatch.setattr(probes, "ping", ping)
        with open_database(tmp_path / "history.sqlite") as db:
            key = db.create("example.com", CTX)
            from functools import partial

            asyncio.run(probes.measure("example.com", CTX, partial(db.append, key)))
            db.finish(key, "complete")
            return db.get(key)

    return run


def test_gateway_replies_are_separate(run_local):
    report = run_local()
    assert (
        len(report["icmp_summary"]) == 1 and report["icmp_summary"][0]["replies"] == 3
    )
    g = report["local"]["gateways"][0]
    assert g["replies"] == 3 and g["median_us"] is None
    assert report["local"]["devices"][0]["dns"] == [DNS]
    assert GATE not in report["network"]["locations"]
    support = escalation(report)
    assert (
        "3 replies" in support
        and GATE not in support
        and DNS not in support
        and ROUTE["source"] not in support
        # The provider report must not name the local adapter.
        and "Ethernet" not in support
    )


def test_high_cpu_is_flagged_as_interference():
    start = {
        "devices": {},
        "defaults": [],
        "proxy": False,
        "ticks": [0, 1000],
        "counters": {},
        "clock": 0,
    }
    end = {
        "devices": {},
        "defaults": [],
        "proxy": False,
        "ticks": [9000, 1000],
        "counters": {},
        "clock": 10_000_000_000,
        "routes": {},
        "memory": 50,
    }
    run = {
        "observation": [
            {"method": "local_start", "detail": start},
            {"method": "local_end", "detail": end},
        ],
        "context": {"adapters": []},
    }
    local = lan.report_local(run)
    assert local["cpu"] == 100
    assert any("High average CPU" in n for n in local["notes"])


def test_silent_gateway_and_working_website(run_local):
    report = run_local("timeout", "no_reply")
    data = report["local"]
    assert data["gateways"][0]["missed"] == 3
    assert any("website responded" in n for n in data["notes"])
    assert not any(f["verdict"] == "bad" for f in report["finding"])


def test_missing_tool_is_not_loss(run_local):
    data = run_local("unavailable", "ping_unavailable")["local"]
    assert data["gateways"][0]["excluded"] == 1 and not data["gateways"][0]["missed"]
    assert "incomplete" in data["title"]


def test_connection_change_excluded_both_directions(run_local, monkeypatch):
    routes = iter([dict(ROUTE), dict(ROUTE, adapter="Wi-Fi")])
    monkeypatch.setattr(lan, "best", lambda ip, devices: next(routes))
    run = run_local()
    assert run["local"]["changed"]
    assert "connection changed" in run["context"]["comparisons"][0]["reason"]
    monkeypatch.setattr(lan, "best", lambda ip, devices: dict(ROUTE))
    fresh = run_local()
    assert not fresh["context"]["comparisons"][0]["samples"]


def test_dns_failure_still_checks_gateway(run_local, monkeypatch):
    async def failed(name, emit, method):
        emit(method, "error", reason="lookup_failed")

    monkeypatch.setattr(probes, "lookup", failed)
    run = run_local()
    assert run["local"]["gateways"][0]["replies"] == 3
    assert not run["icmp_summary"]


def test_route_unavailable(run_local, monkeypatch):
    monkeypatch.setattr(lan, "best", lambda *args: None)
    local = run_local()["local"]
    assert local["paths"][0]["actual"] == "Ethernet"
    assert local["gateways"] == []


def test_gateway_probe_once_per_target(monkeypatch):
    monkeypatch.setattr(lan, "snapshot", snapshot)
    monkeypatch.setattr(lan, "best", lambda ip, devices: dict(ROUTE))
    calls = Counter()

    async def ping(addr, emit, count):
        calls[addr] += 1

    async def trial():
        monitor = lan.Monitor(lambda *a, **kw: None, ping)
        async with asyncio.TaskGroup() as group:
            monitor.schedule(group, {4: HOST}, True)
            assert not monitor.tested
            monitor.schedule(group, {4: HOST}, False)
            monitor.schedule(group, {4: HOST}, False)
        monitor.finish()

    asyncio.run(trial())
    assert calls == {GATE: 1}


def test_older_report_stays_historical(tmp_path, monkeypatch):
    with open_database(tmp_path / "history.sqlite") as db:
        key = db.create("example.com", {"mode": "quick"})
        db.finish(key, "complete")
        monkeypatch.setattr(lan, "snapshot", lambda: pytest.fail("live inspection"))
        assert "local" not in db.get(key)
