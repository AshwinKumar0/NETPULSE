"""Exercise the real probe and report with deterministic HTTP responses."""

import asyncio
import json
import socket

import pytest

from netpulse import probes
from netpulse.database import open_database
from netpulse.reference import final_response

ADAPTERS = [{"name": "Ethernet", "ips": ["192.0.2.10"]}]


def reply(status, location="", code=0):
    return code, f"{status}|0.01|0.02|0.03|0.04|192.0.2.10|{location}"


def check(monkeypatch, *responses):
    requests = []
    results = []

    async def command(tool, *args, stdin_data, **kwargs):
        assert tool == probes.CURL
        assert "--location" not in args and "--insecure" not in args
        assert args[args.index("--proto") + 1] == "=https"
        requests.append((args, stdin_data))
        result = responses[len(requests) - 1]
        if isinstance(result, BaseException):
            raise result
        return result

    monkeypatch.setattr(probes, "command", command)
    asyncio.run(
        probes.https(
            "target.test",
            "192.0.2.1",
            ADAPTERS,
            lambda m, o, **d: results.append((m, o, d)),
        )
    )
    ((method, outcome, data),) = results
    assert (method, outcome) == ("https", "observed")
    return requests, data


@pytest.mark.parametrize("status", [301, 302])
def test_relative_redirect_preserves_first_and_redacts_urls(monkeypatch, status):
    calls, data = check(
        monkeypatch, reply(status, "/page?token=private#fragment"), reply(200)
    )
    assert data["status"] == status
    assert data["follow_up"]["final_status"] == 200
    assert len(calls) == 2
    assert all("--head" in args for args, _ in calls)
    assert b"https://target.test/page?token=private" in calls[1][1]
    assert "private" not in json.dumps(data) and "private" not in str(calls[1][0])


def test_get_after_redirect_and_bounded_body(monkeypatch):
    calls, data = check(
        monkeypatch, reply(301, "/new"), reply(405), reply(200, code=63)
    )
    assert len(calls) == 3
    args, config = calls[2]
    assert "--head" not in args and "--max-filesize" in args and "--limit-rate" in args
    assert config == calls[1][1]
    assert data["follow_up"]["final_status"] == 200
    assert [r["method"] for r in data["follow_up"]["steps"]] == ["HEAD", "GET"]
    assert data["follow_up"]["steps"][-1]["body_limited"]


def test_get_persists_across_302_and_never_retries_get(monkeypatch):
    calls, data = check(monkeypatch, reply(405), reply(302, "/new"), reply(405))
    assert ["--head" in args for args, _ in calls] == [True, False, False]
    assert data["follow_up"]["final_status"] == 405
    assert final_response({"detail": data})["text"] == "Method refused"


@pytest.mark.parametrize(
    "location,reason",
    [
        ("", "missing_location"),
        ("/", "redirect_loop"),
        ("http://other.test/", "blocked_destination"),
        ("https://other.test:8443/", "blocked_destination"),
        ("https://someone@other.test/", "blocked_destination"),
        ("https://127.0.0.1/", "blocked_destination"),
        ("https://other.test/a\nurl=x", "blocked_destination"),
        ("https://other.test/a\\b", "blocked_destination"),
        ("file:///anything", "blocked_destination"),
    ],
)
def test_unsafe_or_missing_redirects_stop(monkeypatch, location, reason):
    calls, data = check(monkeypatch, reply(302, location))
    assert len(calls) == 1
    assert data["follow_up"]["stop_reason"] == reason
    assert data["follow_up"]["final_status"] is None


def test_bounded_chain(monkeypatch):
    calls, data = check(monkeypatch, *(reply(301, f"/part-{i}") for i in range(6)))
    assert len(calls) == 6
    assert data["follow_up"]["stop_reason"] == "redirect_limit"


@pytest.mark.parametrize(
    "ip,accepted",
    [
        ("10.2.3.4", False),
        ("127.0.0.1", False),
        ("169.254.1.1", False),
        ("8.8.8.8", True),
    ],
)
def test_new_host_requires_pinned_public_ip(monkeypatch, ip, accepted):
    def resolve(host, port, *args):
        assert host == "other.test." and port == 443
        return [(socket.AF_INET, 1, 6, "", (ip, 443))]

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    calls, data = check(monkeypatch, reply(302, "https://other.test/"), reply(200))
    if accepted:
        assert "other.test:443:" + ip in calls[-1][0]
        assert data["follow_up"]["steps"][0]["hostname"] == "other.test"
    else:
        assert len(calls) == 1
        assert data["follow_up"]["stop_reason"] == "no_public_address"


@pytest.mark.parametrize(
    "result,reason",
    [
        (TimeoutError(), "command_timeout"),
        (reply(0, code=60), "certificate_validation"),
    ],
)
def test_failed_followup_is_not_a_success(monkeypatch, result, reason):
    _, data = check(monkeypatch, reply(405), result)
    assert data["status"] == 405 and data["follow_up"]["stop_reason"] == reason
    assert final_response({"detail": data})["status"] is None


@pytest.mark.parametrize("status", [200, 403, 404, 500, 307])
def test_other_statuses_unchanged(monkeypatch, status):
    calls, data = check(monkeypatch, reply(status, "/second"))
    assert len(calls) == 1 and "follow_up" not in data


def test_saved_comparison_both_sides(monkeypatch, tmp_path):
    _, target = check(monkeypatch, reply(405), reply(200))
    _, reference = check(monkeypatch, reply(302, "/second"), reply(200))
    reference["follow_up"]["steps"][0]["ip"] = "192.0.2.2"
    with open_database(tmp_path / "history.sqlite") as db:
        key = db.create("target.test", {"mode": "standard", "reference": "ref.test"})
        db.append(key, "https", "observed", family=4, ip="192.0.2.1", **target)
        db.append(
            key, "reference_https", "observed", family=4, ip="192.0.2.2", **reference
        )
        db.finish(key, "complete")
        report = db.get(key)
        (pair,) = report["reference_comparison"]
        assert (
            pair["target_response"] == "Method refused"
            and pair["reference_response"] == "Redirected"
        )
        assert (
            pair["target_final"]["method"] == "GET"
            and pair["reference_final"]["method"] == "HEAD"
        )
        assert (
            pair["target_final"]["status"] == pair["reference_final"]["status"] == 200
        )
        assert pair["label"] == "Follow-up complete"
        assert pair["target_original"] == 405 and pair["reference_original"] == 302
        assert "GET" in pair["advice"] and "redirect" in pair["advice"]
        assert not report["context"]["comparisons"][0]["samples"]
        assert (
            "405" in report["finding"][0]["explanation"]
            and "200" in report["finding"][0]["explanation"]
        )


def test_old_reports_have_no_invented_destination():
    for status in (301, 302, 405):
        final = final_response({"detail": {"status": status}})
        assert final["status"] is None and "Not checked" in final["text"]
