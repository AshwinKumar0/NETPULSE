import pytest

from netpulse.path_health import assess, pairing, profile
from netpulse.path_report import summarize


def route(times=(5, 80, 12)):
    hops = [
        {"ip": str(i) if v else None, "hop": i, "samples": [str(v) if v else "*"] * 3}
        for i, v in enumerate(times, 1)
    ]
    path = summarize(hops, "3", {})
    path.update(
        side="Target",
        adapter="LAN",
        family=4,
        ip="3",
        reached=True,
        web_error=None,
        status=200,
        final_status=200,
    )
    profile(path, [], [])
    return path


def test_silence_and_recovery():
    p = route((5, None, 12))
    assert p["hops"][1]["note"] == "Later hops replied"
    assert "delta" not in p["hops"][2]
    assert "despite" in assess(p, None, {})["title"]
    assert route()["hops"][1]["note"] == "Delay drops later"
    assert "sustained" in assess(route((5, 80, 74)), None, {})["title"]


def test_history_and_divergence():
    p = route()
    q = route()
    q["hops"][1]["ip"] = "changed"
    profile(p, [], [(101, q)])
    assert "hops 2" in p["trend"]
    q["ip"] = "other"
    assert "hop 2" in pairing(p, q)
    q["adapter"] = "vpn"
    assert "unavailable" in pairing(p, q)
    assert "previous_time" not in route()


def test_separate_reference_jitter():
    p = route()
    p["side"] = "Reference"
    rows = [
        {
            "remote_ip": "3",
            "method": method,
            "duration_us": v,
            "detail": {"attempt": i},
            "outcome": "observed",
        }
        for i, (method, v) in enumerate(
            [("icmp", 50000), ("reference_icmp", 3000), ("reference_icmp", 5000)]
        )
    ]
    profile(p, rows, [])
    assert p["ping"]["variation_us"] == 2000
    assert p["ping"]["replies"] == 2


@pytest.mark.parametrize("replies,word", [(0, "local"), (3, "gateway")])
def test_two_failures(replies, word):
    p = route()
    p.update(status=None, final_status=None, web_error="connection_failed")
    q = {**p, "ip": "other"}
    local = {
        "gateways": [
            {"family": 4, "adapter": "LAN", "missed": 3 - replies, "replies": replies}
        ]
    }
    assert word in assess(p, q, local)["title"]
    assert "changed" in assess(p, q, {"changed": True})["title"]
    q["status"] = 200
    assert "Only" in assess(p, q, local)["title"]
    p["web_error"] = "certificate_validation"
    assert "Secure" in assess(p, q, local)["title"]


@pytest.mark.parametrize("status", [301, 302, 405])
def test_original_reply_not_final_access(status):
    p = route()
    p.update(status=status, final_status=None)
    assert "Initial HTTP" in assess(p, None, {})["title"]


def test_different_network_families_do_not_establish_isolation():
    p = route()
    p.update(status=None, final_status=None, web_error="connection_failed")
    q = {**route(), "ip": "other", "family": 6}
    assert "without a matching control" in assess(p, q, {})["title"]
