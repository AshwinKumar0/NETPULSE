"""Additional evidence collected only in Standard and Deep runs."""

import re
import sqlite3
from contextlib import closing
from ipaddress import ip_address
from pathlib import Path

SNAPSHOT = Path(__file__).resolve().parents[1] / "resources/asn.sqlite"


def networks(addresses):
    """Map public addresses locally. Do not contact a remote IP lookup service."""
    matches = {}
    try:
        with closing(
            sqlite3.connect(SNAPSHOT.as_uri() + "?mode=ro&immutable=1", uri=True)
        ) as db:
            imported = db.execute("SELECT imported FROM metadata").fetchone()[0]
            for address in set(addresses):
                ip = ip_address(address)
                if not ip.is_global:
                    continue
                row = db.execute(
                    """SELECT hi,r.asn,name FROM ranges r JOIN owners USING(asn)
                    WHERE family=? AND lo<=? ORDER BY lo DESC LIMIT 1""",
                    (ip.version, ip.packed),
                ).fetchone()
                if row and ip.packed <= row[0]:
                    matches[address] = {"asn": row[1], "owner": row[2]}
            return imported, matches
    except (sqlite3.Error, OSError, TypeError):
        return None, {}


def parse_trace(text):
    hops = []
    for line in text.splitlines():
        m = re.match(
            r"^\s*(\d+)\s+((?:(?:<?\s*\d+\s*ms|\*)\s+){3})(.*)$",
            line + " ",
            re.IGNORECASE,
        )
        if not m:
            continue
        times = [v.replace(" ", "") for v in re.findall(r"<\s*\d+|\d+|\*", m[2])]
        addr = None
        for token in m[3].split():
            try:
                addr = str(ip_address(token.strip("[]")))
                break
            except ValueError:
                continue
        hops.append({"hop": int(m[1]), "ip": addr, "samples": times})
    return hops


async def trace(ip, emit, command, system, settings):
    ip = str(ip_address(ip))
    try:
        code, out = await command(
            system / "tracert.exe",
            "-d",
            "-h",
            str(settings["hop_limit"]),
            "-w",
            str(settings["hop_wait_ms"]),
            ip,
            timeout=settings["trace_timeout_s"],
        )
    except TimeoutError:
        emit("route", "timeout", reason="route_budget_exhausted")
        return
    except OSError:
        emit("route", "unavailable", reason="tracert_unavailable")
        return
    hops = parse_trace(out)
    date, mapping = networks([ip] + [h["ip"] for h in hops if h["ip"]])
    for hop in hops:
        hop.update(mapping.get(hop["ip"], {}))
    emit(
        "route",
        "observed" if hops else "unavailable",
        exit_code=code,
        hops=hops,
        reached=any(h["ip"] == ip for h in hops),
        asn_imported=date,
        asn_source="IPtoASN",
        destination=mapping.get(ip),
        reason=None if hops else "no_parseable_hops",
    )
