"""Offline regression cases for incomplete reports and mixed outcomes."""

import pytest

from netpulse.analysis import assessments, summarize
from netpulse.database import interpret
from netpulse.intelligence import additional_findings
from netpulse.reference import comparison_rows, final_response, follow_finding


def obs(method, outcome="observed", **detail):
    return {
        "method": method,
        "outcome": outcome,
        "detail": detail,
        "id": method,
        "adapter": "LAN",
        "family": 4,
        "remote_ip": "192.0.2.2" if method.startswith("reference") else "192.0.2.1",
    }


def compare(target, ref, state="complete", changed=False):
    return comparison_rows(
        {
            "context": {"reference": "ref.test"},
            "hostname": "target.test",
            "state": state,
            "local": {"changed": changed},
            "observation": [target, ref],
        }
    )[0]


def healthy(method="reference_https"):
    return obs(method, status=200, tls_verified=True, proxy="direct", request="HEAD /")


@pytest.mark.parametrize("outcome", ["unavailable", "skipped", "cancelled"])
def test_non_attempts(outcome):
    assert not list(assessments([obs("dns", outcome)]))
    assert not list(
        additional_findings([obs("dns", "timeout"), obs("dns_retry", outcome)])
    )
    target = obs("https", outcome)
    assert interpret(target)[0] == "inconclusive"
    assert compare(target, healthy())["label"] == "Limited"
    assert (
        compare(healthy("https"), obs("reference_https", outcome))["label"] == "Limited"
    )
    assert next(iter(additional_findings([target, healthy()])))[2] == "inconclusive"


def test_direct_dns_rcodes_are_interpreted():
    system = obs("dns", "error", reason="lookup_failed")
    nx = obs("dns_record", record_type="A", rcode="NXDOMAIN", answers=[])
    (finding,) = assessments([system, nx])
    assert finding[0] == "Name resolution" and finding[1] == "medium"
    assert "NXDOMAIN" in finding[3]

    servfail = obs("dns_record", record_type="AAAA", rcode="SERVFAIL", answers=[])
    (finding,) = assessments([system, servfail])
    assert finding[1] == "low" and "SERVFAIL" in finding[3]

    nodata = obs("dns_record", record_type="A", rcode="NODATA", answers=[])
    answered = obs("dns_record", record_type="A", answers=["192.0.2.1"])
    (finding,) = assessments([nodata, answered])
    assert finding[0] == "DNS comparison" and finding[2] == "unrated"

    (finding,) = assessments(
        [obs("dns_record", record_type="A", rcode="SERVFAIL", answers=[]), answered]
    )
    assert "SERVFAIL" in finding[3] and finding[2] == "unrated"

    # AAAA NODATA beside a working A answer is not a fault (RFC 2308).
    aaaa_nodata = obs("dns_record", record_type="AAAA", rcode="NODATA", answers=[])
    assert not list(assessments([aaaa_nodata, answered]))


def test_dns_records_with_incomplete_or_same_resolver_metadata():
    a = obs("dns_record", record_type="A", answers=["192.0.2.1"])
    b = obs("dns_record", "timeout", record_type="A", answers=["192.0.2.2"])
    assert not list(assessments([a, b]))
    b["outcome"] = "observed"
    assert "across queries" in next(iter(assessments([a, b])))[3]


def test_server_error_is_not_masked_by_missed_ping():
    findings = list(
        assessments(
            [obs("https", status=503), obs("icmp", "timeout", reason="no_reply")]
        )
    )
    assert {r[0] for r in findings} == {"Protocol comparison", "HTTP"}


def test_route_missing_reached_is_unknown():
    assert not list(assessments([obs("route")]))
    assert next(iter(assessments([obs("route", reached=False)])))[2] == "inconclusive"


@pytest.mark.parametrize("outcome", ["error", "timeout"])
def test_partial_status_is_not_success(outcome):
    t = obs("https", outcome, status=200)
    assert interpret(t)[0] == "inconclusive"
    assert compare(t, healthy())["label"] == "Limited"


def test_no_unverified_success():
    t = obs("https", status=200, tls_verified=False)
    assert interpret(t)[0] == "inconclusive"
    assert final_response(t)["text"] != "Success"


@pytest.mark.parametrize(
    "steps", [[], [{"status": 503}], [{"status": 200, "outcome": "error"}]]
)
def test_incomplete_chain(steps):
    t = obs("https", status=301, follow_up={"steps": steps, "final_status": 200})
    assert follow_finding(t)[0] == "inconclusive"
    assert compare(t, healthy())["label"] == "Limited"


@pytest.mark.parametrize(
    "state,label",
    [("running", "In progress"), ("cancelled", "Incomplete"), ("complete", "Limited")],
)
def test_local_change_does_not_mask_state(state, label):
    assert compare(healthy("https"), healthy(), state, True)["label"] == label


def test_excluded_pings_never_become_loss():
    r = summarize(
        [obs("icmp", "skipped", attempt=1), obs("icmp", "cancelled", attempt=2)]
    )
    assert r["excluded"] == 2 and r["nonresponse_pct"] is None
