import asyncio
import json
from datetime import UTC, datetime, timedelta

import dns.flags
import dns.message
import dns.rcode
import dns.rrset
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from netpulse import certificates, dns_checks, probes
from netpulse.database import MODES, open_database

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def pem(expiry, issuer="Example CA", start=-5):
    key = ed25519.Ed25519PrivateKey.generate()

    def name(s):
        return x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, s)])

    cert = (
        x509.CertificateBuilder()
        .subject_name(name("example.test"))
        .issuer_name(name(issuer))
        .public_key(key.public_key())
        .serial_number(7)
        .not_valid_before(NOW + timedelta(days=start))
        .not_valid_after(NOW + timedelta(days=expiry))
        .sign(key, None)
    )
    return cert.public_bytes(serialization.Encoding.PEM).decode()


@pytest.mark.parametrize(
    "start,end,state",
    [
        (-5, 90, "In date"),
        (-5, 30, "Expires soon"),
        (-5, 1, "Expires soon"),
        (-5, -1, "Expired"),
        (2, 60, "Not yet valid"),
    ],
)
def test_validity(start, end, state):
    result = certificates.describe(pem(end, start=start) + pem(100), NOW)
    assert result["state"] == state and result["chain_count"] == 2
    assert len(result["sha256"]) == 64 and "BEGIN" not in json.dumps(result)


def test_rejected_even_with_handshake_time(monkeypatch):
    async def command(*args, **kwargs):
        return 60, "000|0.001|0.002|0|0.003|192.0.2.5|" + certificates.MARKER + pem(100)

    monkeypatch.setattr(probes, "command", command)
    outcome, d, _ = asyncio.run(
        probes._web_request(
            "example.test", "192.0.2.1", [], "https://example.test/", "HEAD", 8
        )
    )
    assert outcome == "error" and d["tls_verified"] is False
    assert d["certificate"]["issuer"] == "CN=Example CA"


def test_issuer_and_expiry_history(tmp_path):
    with open_database(tmp_path / "db") as db:
        for issuer in ("A", "B"):
            key = db.create("example.test", {})
            cert = certificates.describe(pem(20, issuer), NOW)
            db.append(
                key,
                "https",
                "observed",
                hostname="example.test",
                ip="192.0.2.2",
                adapter="LAN",
                family=4,
                tls_verified=True,
                status=200,
                certificate=cert,
            )
            db.finish(key, "complete")
        report = db.get(key)
        assert {"Certificate dates", "Certificate issuer"} <= {
            f["scope"] for f in report["finding"]
        }
        assert report["observation"][0]["detail"]["certificate"]["days"] == 20


def response(kind="A"):
    return dns.message.make_response(dns.message.make_query("example.test.", kind))


def test_alias_ttl():
    r = response()
    r.flags |= dns.flags.AD
    r.answer.extend(
        [
            dns.rrset.from_text("example.test.", 20, "IN", "CNAME", "cdn.test."),
            dns.rrset.from_text("cdn.test.", 50, "IN", "A", "192.0.2.4"),
        ]
    )
    data = dns_checks.details(dns.message.from_wire(r.to_wire()), "A")
    assert (
        data["authenticated"] and data["ttl"] == 50 and data["aliases"] == ["cdn.test."]
    )
    assert data["answers"] == ["192.0.2.4"]


@pytest.mark.parametrize(
    "code,expected", [(0, "NODATA"), (2, "SERVFAIL"), (3, "NXDOMAIN"), (5, "REFUSED")]
)
def test_negative_cache(code, expected):
    r = response("AAAA")
    r.set_rcode(code)
    r.authority.append(
        dns.rrset.from_text(
            "test.", 300, "IN", "SOA", "ns.test. hostmaster.test. 1 2 3 4 20"
        )
    )
    data = dns_checks.details(r, "AAAA")
    assert data["rcode"] == expected
    assert data.get("negative_ttl") == (20 if code in (0, 3) else None)


@pytest.mark.parametrize(
    "mode,server,count",
    [("standard", "1.1.1.1", 2), ("deep", "192.0.2.1", 6), ("deep", "1.1.1.1", 8)],
)
def test_only_configured(monkeypatch, mode, server, count):
    monkeypatch.setattr(
        dns_checks.dns.asyncresolver,
        "Resolver",
        lambda: type("Resolver", (), {"nameservers": [server]})(),
    )
    records = []

    async def exchange(host, addr, kind, proto, limit):
        assert addr == server
        if proto == "DoT":
            raise TimeoutError()
        return response(kind), proto

    monkeypatch.setattr(dns_checks, "exchange", exchange)
    asyncio.run(
        dns_checks.dns_records(
            "example.test", lambda *args, **kw: records.append(kw), MODES[mode]
        )
    )
    assert len(records) == count and all(r["resolver"] == server for r in records)
    if count == 8:
        assert any(r.get("reason") == "dns_timeout" for r in records)
