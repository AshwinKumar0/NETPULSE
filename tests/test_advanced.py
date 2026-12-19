import asyncio

import pytest
from test_quick import base, client, fixture

from netpulse.advanced import networks, parse_trace
from netpulse.analysis import assessments, summarize
from netpulse.database import MODES, open_database
from netpulse.probes import measure


def test_gaps_and_loss():
    rows = []
    for i, v in enumerate([20, 24, None, None, 40, "error", 50]):
        rows.append(
            {
                "outcome": "timeout"
                if v is None
                else "error"
                if v == "error"
                else "observed",
                "duration_us": v * 1000 if type(v) is int else None,
                "detail": {
                    "attempt": i + 1,
                    "reason": "no_reply" if v is None else None,
                },
            }
        )
    assert summarize(rows) == {
        "sent": 7,
        "replies": 4,
        "bounded": 0,
        "missed": 2,
        "excluded": 1,
        "nonresponse_pct": 33.33,
        "longest_burst": 2,
        "min_us": 20000,
        "mean_us": 33500,
        "median_us": 32000,
        "max_us": 50000,
        "std_us": 12114,
        "variation_us": 4000,
        "pairs": 1,
    }
    assert summarize(rows[5:6])["nonresponse_pct"] is None
    assert summarize(rows[2:4])["median_us"] is None


def test_bounded_replies_are_counted_not_timed():
    rows = [
        {"outcome": "observed", "duration_us": 20000, "detail": {"attempt": 1}},
        {
            "outcome": "observed",
            "duration_us": None,
            "detail": {"attempt": 2, "below_ms": 1},
        },
        {"outcome": "observed", "duration_us": 24000, "detail": {"attempt": 3}},
    ]
    result = summarize(rows)
    assert result["bounded"] == 1 and result["replies"] == 3
    # Exact-RTT statistics stay conditional on the two exact replies.
    assert result["median_us"] == 22000 and result["pairs"] == 0
    assert result["variation_us"] is None


def test_path_gaps():
    hops = parse_trace("""Tracing route
      1   <1 ms    1 ms     2 ms  192.168.1.1
      2     *       *        *    Request timed out.
      3    15 ms    *     14 ms  2001:db8::5
      Trace complete.""")
    assert [h["ip"] for h in hops] == ["192.168.1.1", None, "2001:db8::5"]
    assert hops[0]["samples"] == ["<1", "1", "2"]
    assert hops[1]["samples"] == ["*"] * 3


def test_trace_reached_expanded_ipv6(monkeypatch):
    from netpulse import advanced

    async def command(tool, *args, **kwargs):
        return 0, " 1  5 ms  6 ms  7 ms  2001:db8::1\nTrace complete."

    seen = []
    asyncio.run(
        advanced.trace(
            "2001:db8:0:0:0:0:0:1",
            lambda m, o, **kw: seen.append((o, kw)),
            command,
            __import__("pathlib").Path("."),
            {"hop_limit": 20, "hop_wait_ms": 400, "trace_timeout_s": 5},
        )
    )
    assert seen[0][0] == "observed" and seen[0][1]["reached"] is True


def test_handshake_failure_classification(monkeypatch):
    import ssl as ssl_module

    from netpulse import certificates

    async def refused(*args, **kwargs):
        raise ConnectionRefusedError("refused")

    async def negotiation(*args, **kwargs):
        raise ssl_module.SSLError("wrong version")

    for fake, outcome, reason in [
        (refused, "error", "connection_failed"),
        (negotiation, "error", "tls_negotiation"),
    ]:
        monkeypatch.setattr(asyncio, "open_connection", fake)
        seen = []
        asyncio.run(
            certificates.handshake(
                "example.test",
                "192.0.2.1",
                lambda m, o, **kw: seen.append((o, kw)),
                False,
            )
        )
        assert seen == [(outcome, {"hostname": "example.test", "reason": reason})]


def test_offline_lookup():
    date, data = networks(["1.1.1.1", "2606:4700:4700::1111", "10.0.0.1"])
    assert date and len(data) == 2
    assert {row["asn"] for row in data.values()} == {13335}


@pytest.mark.parametrize("mode", list(MODES))
def test_profiles(tmp_path, mode):
    with client(tmp_path, fixture) as c:
        resp = c.post(base, json={"hostname": "example.com", "mode": mode})
        assert resp.status_code == 202
        result = c.get(base + "/" + resp.json()["id"] + "/report").json()
        assert result["mode"] == mode
        assert result["context"]["settings"] == MODES[mode]
        assert result["profile_revision_id"] == mode + "-v1"
        assert c.get(base).json()["items"][0]["mode"] == mode


def test_unmatched_profile(tmp_path):
    with client(tmp_path, fixture) as c:
        assert (
            c.post(
                base,
                json={
                    "hostname": "example.com",
                    "mode": "deep",
                    "profile_revision_id": "quick-v1",
                },
            ).status_code
            == 422
        )


def test_conflicting_evidence(tmp_path):
    with open_database(tmp_path / "test.db") as db:
        key = db.create("example.com", {"mode": "deep"})
        db.append(key, "icmp", "timeout", ip="192.0.2.1", reason="no_reply")
        db.append(key, "https", "observed", ip="192.0.2.1", status=200)
        db.append(key, "route", "observed", reached=False)
        db.finish(key, "complete")
        report = db.get(key)
        assert {f["verdict"] for f in report["finding"]} == {
            "good",
            "unrated",
            "inconclusive",
        }
        assert any(f["confidence"] == "low" for f in report["finding"])
        assert len(report["finding_evidence"]) == 4


def test_dns_disagreement():
    records = [
        {"method": "dns_record", "detail": {"record_type": "A", "answers": [a]}}
        for a in ["192.0.2.1", "192.0.2.2"]
    ]
    assert next(iter(assessments(records)))[2] == "unrated"
    records[1]["detail"]["record_type"] = "AAAA"
    assert not list(assessments(records))


def test_deep_path_and_direct_dns_when_system_fails(monkeypatch):
    import socket

    from netpulse import probes

    def fail(*args, **kwargs):
        raise socket.gaierror()

    async def direct(host, store, settings):
        store("dns_record", "observed", record_type="A", answers=["192.0.2.1"])

    monkeypatch.setattr(socket, "getaddrinfo", fail)
    monkeypatch.setattr(probes, "dns_records", direct)
    events = []
    asyncio.run(
        measure(
            "example.test",
            {"mode": "deep"},
            lambda m, o, **kw: events.append({"method": m, "outcome": o, "detail": kw}),
        )
    )
    assert next(iter(assessments(events)))[0] == "Name resolution"
