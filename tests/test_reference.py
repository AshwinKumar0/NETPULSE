import pytest

from netpulse.database import open_database


@pytest.fixture
def run(tmp_path):
    with open_database(tmp_path / "history.sqlite") as db:
        key = db.create("example.com", {"mode": "standard", "reference": "example.org"})
        yield db, key


def web(
    run,
    method="https",
    status=200,
    ip="192.0.2.1",
    family=4,
    adapter="Ethernet",
    **details,
):
    db, key = run
    db.append(
        key,
        method,
        "observed" if status else "timeout",
        family=family,
        ip=ip,
        adapter=adapter,
        status=status,
        tls_verified=bool(status),
        request="HEAD /",
        proxy="direct",
        **details,
    )


def finish(run):
    db, key = run
    db.finish(key, "complete")
    return db.get(key)["reference_comparison"]


def test_saved_redirect_explains_actual_limitation(run):
    db, key = run
    web(run, ttfb_us=125517)
    web(run, "reference_https", 301, "192.0.2.2", ttfb_us=205229)
    (pair,) = finish(run)
    assert pair["label"] == "Limited"
    assert pair["target_response"] == "Success"
    assert pair["reference_response"] == "Redirected"
    assert "example.org sent a redirect" in pair["title"]
    assert db.recent()["items"][0]["reference"] == "example.org"
    assert (
        "301"
        in next(f for f in db.get(key)["finding"] if f["scope"] == "Reference")[
            "explanation"
        ]
    )
    old = "No independent comparison on a matching adapter."
    with db.db:
        db.db.execute(
            "UPDATE finding SET explanation=? WHERE scope='Reference'", (old,)
        )
    translated = next(f for f in db.get(key)["finding"] if f["scope"] == "Reference")
    assert translated["original_explanation"] == old
    assert "301" in translated["explanation"]
    assert (
        db.db.execute(
            "SELECT explanation FROM finding WHERE scope='Reference'"
        ).fetchone()[0]
        == old
    )


@pytest.mark.parametrize(
    "status,ip,adapter,fragment",
    [
        (200, "192.0.2.2", "Ethernet", "responded successfully"),
        (200, "192.0.2.1", "Ethernet", "same IP"),
        (200, "192.0.2.2", "Wi-Fi", "different network"),
        (200, "192.0.2.2", None, "could not be identified"),
        (403, "192.0.2.2", "Ethernet", "HTTP 403"),
        (None, "192.0.2.2", "Ethernet", "No HTTP response"),
    ],
)
def test_comparability(run, status, ip, adapter, fragment):
    web(run)
    web(run, "reference_https", status, ip, adapter=adapter)
    (pair,) = finish(run)
    assert fragment in pair["title"]


def test_method_refused_is_not_an_outage(run):
    web(run, status=405)
    web(run, "reference_https", 405, "192.0.2.2")
    (pair,) = finish(run)
    assert "Both sites replied" in pair["title"]
    assert "HEAD" in pair["advice"]


def test_different_families_never_paired(run):
    web(run)
    web(run, "reference_https", 200, "2001:db8::1", 6)
    v4, v6 = finish(run)
    assert v4["family"] == 4 and v4["reference_id"] is None
    assert v6["family"] == 6 and v6["target_id"] is None
    assert v4["label"] == v6["label"] == "Limited"


def test_missing_lookup_and_incomplete_data(run):
    db, key = run
    assert db.get(key)["reference_comparison"][0]["label"] == "In progress"
    db.append(key, "reference_dns", "error", reason="lookup_failed")
    web(run)
    (pair,) = finish(run)
    assert pair["reference_response"] == "Name lookup failed"
    assert pair["reference_id"] is None


def test_final_attempt_used(run):
    db, key = run
    web(run, status=None)
    web(run, "https_retry")
    web(run, "reference_https", 200, "192.0.2.2")
    (pair,) = finish(run)
    assert pair["retry"]
    assert pair["target_id"] == db.get(key)["observation"][1]["id"]
    assert pair["label"] == "Direct replies"


def test_no_reference_keeps_ordinary_report(run):
    finish(run)
    db, _ = run
    key = db.create("example.com", {"mode": "quick"})
    db.finish(key, "complete")
    assert "reference_comparison" not in db.get(key)
