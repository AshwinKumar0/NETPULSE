import asyncio
import gzip
import io
from time import sleep

import pytest
from test_quick import base, client

from netpulse import atlas, routing
from netpulse.database import open_database
from netpulse.path_report import escalation, km, summarize


@pytest.mark.parametrize(
    "ip",
    [
        "10.1.1.1",
        "127.0.0.1",
        "::1",
        "fe80::1%4",
        "224.0.0.1",
        "100.64.0.1",
        "192.0.2.1",
        "::ffff:10.0.0.1",
        "not an ip",
    ],
)
def test_non_public_stays_local(tmp_path, ip):
    assert not atlas.public(ip)
    assert atlas.lookup(tmp_path, [ip])["locations"][ip] == {"ip": ip, "public": False}


def test_bundled_data_and_corrupt_update(tmp_path):
    for k in atlas.KINDS:
        (tmp_path / f"{k}.mmdb").write_bytes(b"bad")
    report = atlas.lookup(tmp_path, ["1.1.1.1", "2606:4700:4700::1111"])
    assert report["city_date"] and report["asn_date"]
    for item in report["locations"].values():
        assert item["country"] and item["asn"] == 13335
        assert item["edge"] and item["confidence"] == "Low"
        assert item["radius"] is None


def test_update_rejects_corruption(tmp_path, monkeypatch):
    data = tmp_path / "city.mmdb"
    data.write_bytes(b"previous")
    page = (
        b'SHA1SUM</dt><dd class="small">'
        + b"0" * 40
        + b"</dd> https://download.db-ip.com/free/dbip-city-lite-2030-01.mmdb.gz"
    )
    monkeypatch.setattr(
        atlas,
        "download",
        lambda url: io.BytesIO(
            gzip.compress(b"truncated") if url.endswith(".gz") else page
        ),
    )
    with pytest.raises(ValueError, match="Incomplete"):
        atlas.refresh(tmp_path, "city")
    assert data.read_bytes() == b"previous"


def test_refresh_backoff(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(atlas, "database", lambda *args: (None, None))

    def fail(folder, kind):
        called.append(kind)
        raise OSError()

    monkeypatch.setattr(atlas, "refresh", fail)
    atlas.update_if_due(tmp_path)
    atlas.update_if_due(tmp_path)
    assert called == ["asn", "city"]


def hop(index, ip, samples=("12", "14", "*")):
    return {"ip": ip, "hop": index, "samples": list(samples)}


def test_path_metrics_and_gaps():
    points = {
        "a": {"ip": "a", "public": True, "asn": 1, "country": "IN", "lat": 0, "lon": 0},
        "b": {"ip": "b", "public": True, "asn": 2, "country": "SG", "lat": 1, "lon": 0},
    }
    path = summarize(
        [
            hop(1, "a"),
            hop(2, "a"),
            hop(3, None, ("*", "*", "*")),
            hop(4, "b", ("99", "<1", "*")),
        ],
        "b",
        points,
    )
    assert path["scope"] == "International estimate" and path["distance"] == 111
    assert [g["median"] for g in path["groups"]] == [13, 99]
    assert "rise" not in path and "next_asn" not in path
    assert km({}, points["a"]) is None
    assert summarize([hop(1, "b")], "b", points)["scope"] == "Unknown"


def test_saved_history_and_export(tmp_path, monkeypatch):
    with open_database(tmp_path / "d.sqlite") as db:
        for ip in ("8.8.8.8", "9.9.9.9"):
            key = db.create(
                "example.org", {"mode": "deep", "reference": "other.example"}
            )
            db.append(key, "https", "observed", ip="1.1.1.1", family=4, status=200)
            db.append(
                key, "reference_https", "observed", ip="8.8.4.4", family=4, status=200
            )
            db.append(
                key,
                "route",
                "observed",
                ip="1.1.1.1",
                family=4,
                reached=True,
                hops=[hop(1, "10.0.0.1"), hop(2, ip), hop(3, "1.1.1.1")],
            )
            db.finish(key, "complete")
        report = db.get(key)
        path = report["network"]["paths"][0]
        assert path["changes"] == 1 and path["prior_route"]["sequence"] == [
            15169,
            13335,
        ]
        assert "different ASNs" in report["network"]["notes"][0]
        assert path["next_asn"] == 13335
        text = escalation(report)
        assert "10.0.0.1" not in text and "AS13335" in text
        monkeypatch.setattr(
            "netpulse.path_report.lookup", lambda *a: pytest.fail("recalculated")
        )
        assert db.get(key) == report


def test_optional_verification_excludes_hops(monkeypatch):
    calls = []

    def answer(endpoint, resource, **params):
        calls.append((endpoint, resource))
        return {
            "network-info": {"prefix": "1.1.1.0/24", "asns": ["13335"]},
            "rpki-validation": {"status": "valid"},
            "bgp-update-activity": {
                "updates": [{"announcements": 6, "withdrawals": 2}],
                "query_starttime": "a",
                "query_endtime": "b",
            },
        }.get(endpoint, {})

    monkeypatch.setattr(routing, "request", answer)
    rows = [
        {"method": method, "remote_ip": ip}
        for method, ip in [
            ("https", "1.1.1.1"),
            ("reference_https", "10.0.0.1"),
            ("route", "8.8.8.8"),
            ("https", "1.1.1.1"),
        ]
    ]
    data = asyncio.run(routing.verify({"observation": rows}))
    assert list(data["results"]) == ["1.1.1.1"]
    dest = data["results"]["1.1.1.1"]
    assert dest["rpki"] == "valid" and dest["withdrawals"] == 2
    assert calls.count(("network-info", "1.1.1.1")) == 1


def test_optional_api_and_offline_fallback(tmp_path, monkeypatch):
    calls = []

    def no_connection(url):
        calls.append(url)
        raise OSError()

    async def probe(name, ctx, emit):
        emit("https", "observed", family=4, ip="1.1.1.1", status=200)

    monkeypatch.setattr(routing, "download", no_connection)
    with client(tmp_path, probe) as c:
        for flag in (False, True):
            path = (
                base
                + "/"
                + c.post(
                    base, json={"hostname": "example.org", "verify_online": flag}
                ).json()["id"]
            )
            for _ in range(50):
                result = c.get(path).json()
                if result["state"] != "running":
                    break
                sleep(0.02)
            assert result["state"] == "complete"
            assert bool(calls) == flag
            assert bool(result["network"]["verification"]) == flag
            assert result["network"]["paths"][0]["asn"] == 13335
            count = len(calls)
            assert c.get(path + "/report").json() == result and len(calls) == count
