"""Certificate metadata from the pinned curl request and an independent Deep handshake."""

import asyncio
import hashlib
import re
import ssl
import time
from datetime import UTC, datetime

from cryptography import x509
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes

WARNING_DAYS = 30
MARKER = "\nNetPulse-Certificates\n"


def describe(raw, now=None):
    blocks = re.findall(
        r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", raw, re.DOTALL
    )
    if not blocks:
        return None
    try:
        leaf = x509.load_pem_x509_certificate(blocks[0].encode("ascii"))
        now = now or datetime.now(UTC)
        start, end = leaf.not_valid_before_utc, leaf.not_valid_after_utc
        remaining = (end - now).total_seconds()
        state = (
            "Expired"
            if remaining <= 0
            else "Not yet valid"
            if now < start
            else "Expires soon"
            if remaining <= WARNING_DAYS * 86400
            else "In date"
        )
        return {
            "subject": leaf.subject.rfc4514_string(),
            "issuer": leaf.issuer.rfc4514_string(),
            "start": start.isoformat(),
            "end": end.isoformat(),
            "days": int(remaining // 86400),
            "state": state,
            "threshold": WARNING_DAYS,
            "observed": now.isoformat(),
            "sha256": leaf.fingerprint(hashes.SHA256()).hex(),
            "chain_count": len(blocks),
        }
    except (ValueError, UnsupportedAlgorithm, OverflowError):
        return None


async def handshake(host, ip, emit, reference):
    method = "reference_tls" if reference else "tls"
    writer = None
    started = time.perf_counter_ns()
    try:
        async with asyncio.timeout(7):
            ctx = await asyncio.to_thread(ssl.create_default_context)
            ctx.set_alpn_protocols(["h2", "http/1.1"])
            _, writer = await asyncio.open_connection(
                ip, 443, ssl=ctx, server_hostname=host, ssl_handshake_timeout=5
            )
            session = writer.get_extra_info("ssl_object")
            emit(
                method,
                "observed",
                duration=(time.perf_counter_ns() - started) // 1000,
                hostname=host,
                version_name=session.version(),
                cipher=session.cipher()[0],
                alpn=session.selected_alpn_protocol(),
                sha256=hashlib.sha256(
                    session.getpeercert(binary_form=True)
                ).hexdigest(),
            )
    except ssl.SSLCertVerificationError as exc:
        emit(
            method,
            "error",
            hostname=host,
            reason="certificate_validation",
            verify_code=exc.verify_code,
            verify_message=exc.verify_message,
        )
    except TimeoutError:
        emit(method, "timeout", hostname=host, reason="tls_timeout")
    except ssl.SSLError:
        # A negotiation failure is a failed attempt, not unavailable evidence.
        # Certificate verification errors are handled above.
        emit(method, "error", hostname=host, reason="tls_negotiation")
    except ConnectionError:
        emit(method, "error", hostname=host, reason="connection_failed")
    except (OSError, ValueError, NotImplementedError):
        emit(method, "unavailable", hostname=host, reason="tls_unavailable")
    finally:
        if writer:
            writer.close()


def alerts(db, run):
    for row in run["observation"]:
        if row["method"] not in ("https", "https_retry", "reference_https"):
            continue
        d = row["detail"]
        for item in [d, *d.get("follow_up", {}).get("steps", [])]:
            cert = item.get("certificate")
            if not cert:
                continue
            host = item.get("hostname") or run["hostname"]
            if cert["state"] != "In date":
                msg = f"{host} · {cert['state']} · certificate valid from {cert['start'][:10]} to {cert['end'][:10]} UTC."
                yield (
                    "Certificate dates",
                    "high",
                    "warning",
                    msg,
                    "Confirm the PC clock and ask the site owner to check renewal.",
                    [row],
                )
            if item is not d or not d.get("tls_verified"):
                continue
            old = db.execute(
                """SELECT json_extract(o.detail,'$.certificate.issuer') FROM observation o JOIN run r ON o.run_id=r.id
                 WHERE r.state='complete' AND r.ended_ms<=? AND r.id!=? AND o.remote_ip=? AND o.adapter=?
                 AND o.method IN ('https','https_retry','reference_https') AND json_extract(o.detail,'$.hostname')=?
                 AND json_extract(o.detail,'$.tls_verified')=1 AND json_extract(o.detail,'$.certificate.issuer') IS NOT NULL
                 ORDER BY r.started_ms DESC,o.seq DESC LIMIT 1""",
                (run["started_ms"], run["id"], row["remote_ip"], row["adapter"], host),
            ).fetchone()
            if old and old[0] != cert["issuer"]:
                yield (
                    "Certificate issuer",
                    "high",
                    "unrated",
                    f"{host} changed issuer from {old[0]} to {cert['issuer']}.",
                    "Routine renewal or managed inspection can change the issuer. Compare another trusted connection.",
                    [row],
                )
