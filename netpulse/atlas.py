"""Offline DB-IP snapshots. Download only whole public databases, never lookup keys."""

import gzip
import hashlib
import re
import tempfile
import threading
import time
import urllib.request
from contextlib import ExitStack
from datetime import UTC, datetime
from http.client import HTTPException
from ipaddress import ip_address
from pathlib import Path

import maxminddb

from .advanced import networks

BUNDLE = Path(__file__).resolve().parents[1] / "resources"
KINDS = ("asn", "city")
USER_AGENT = "NetPulse/0.4 (Windows diagnostics)"
LOCK = threading.Lock()


def public(value):
    try:
        addr = ip_address(value)
        return (
            addr.is_global
            and not addr.is_multicast
            and not getattr(addr, "ipv4_mapped", None)
            and "%" not in str(value)
        )
    except ValueError:
        return False


def database(stack, folder, kind):
    for base in (folder, BUNDLE):
        try:
            reader = stack.enter_context(
                maxminddb.open_database(str(base / f"{kind}.mmdb"))
            )
            meta = reader.metadata()
            if meta.database_type.lower().startswith("dbip-" + kind + "-lite"):
                return reader, datetime.fromtimestamp(
                    meta.build_epoch, UTC
                ).date().isoformat()
        except (OSError, ValueError, OverflowError, maxminddb.InvalidDatabaseError):
            continue
    return None, None


def read(reader, addr):
    if reader:
        try:
            return reader.get(addr) or {}
        except (OSError, ValueError, maxminddb.InvalidDatabaseError):
            pass
    return {}


def provider(owner, asn):
    # Names are hints only. A shared edge network may also host unicast services.
    name = (owner or "").casefold()
    if asn in (13335, 20940, 54113, 16625, 60068) or any(
        w in name
        for w in (
            "cloudflare",
            "akamai",
            "fastly",
            "edgecast",
            "cdn77",
            "cloudfront",
            "bunnycdn",
        )
    ):
        return "CDN / edge"
    if asn in (15169, 16509, 8075, 14618, 396982, 32934) or any(
        w in name
        for w in (
            "amazon",
            "microsoft",
            "google",
            "digitalocean",
            "hetzner",
            "alibaba cloud",
            "ovh",
            "linode",
            "oracle cloud",
            "meta platforms",
        )
    ):
        return "Cloud / platform"
    if any(
        w in name
        for w in (
            "telecom",
            "broadband",
            "airtel",
            "jio",
            "communications",
            "internet service",
            "cable",
            "vodafone",
            "fiber",
            "fibre",
            "tata teleservices",
        )
    ):
        return "ISP / carrier"
    return "Unclassified"


def lookup(folder, ips):
    data = {}
    with ExitStack() as stack:
        geo, city_date = database(stack, folder, "city")
        org, asn_date = database(stack, folder, "asn")
        for ip in dict.fromkeys(filter(None, ips)):
            if not public(ip):
                data[ip] = {"ip": ip, "public": False}
                continue
            info = read(geo, ip)
            loc = info.get("location", {})
            country = info.get("country", {})
            region = (info.get("subdivisions") or [{}])[0]
            owner = read(org, ip)
            data[ip] = {
                "ip": ip,
                "public": True,
                "country": country.get("iso_code"),
                "country_name": country.get("names", {}).get("en"),
                "region": region.get("names", {}).get("en"),
                "city": info.get("city", {}).get("names", {}).get("en"),
                "lat": loc.get("latitude"),
                "lon": loc.get("longitude"),
                "radius": loc.get("accuracy_radius"),
                "asn": owner.get("autonomous_system_number"),
                "owner": owner.get("autonomous_system_organization"),
            }
    missing = [k for k, r in data.items() if r["public"] and not r.get("asn")]
    if missing:
        date, fallback = networks(missing)
        for ip, item in fallback.items():
            data[ip].update(**item, source="IPtoASN", imported=date)
    for rec in data.values():
        if rec["public"]:
            rec["kind"] = provider(rec.get("owner"), rec.get("asn"))
            rec["edge"] = rec["kind"] in ("CDN / edge", "Cloud / platform")
            rec["confidence"] = (
                "Unknown"
                if not rec.get("country")
                else "Low"
                if rec["edge"]
                else "Approximate"
                if rec.get("city")
                else "Country only"
            )
    return {"locations": data, "city_date": city_date, "asn_date": asn_date}


def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=18)


def refresh(folder, kind):
    # DB-IP publishes the checksum of the uncompressed MMDB beside the HTTPS link.
    with download(f"https://db-ip.com/db/download/ip-to-{kind}-lite") as page:
        html = page.read(1_000_000).decode("utf8")
    link = re.search(
        r"https://download\.db-ip\.com/free/dbip-"
        + kind
        + r"-lite-\d{4}-\d\d\.mmdb\.gz",
        html,
    )
    if not link:
        raise ValueError("No current MMDB link")
    expected = re.findall(
        r"SHA1SUM</dt>\s*<dd[^>]*>([0-9a-f]{40})</dd>", html[: link.start()]
    )
    if not expected:
        raise ValueError("No published checksum")
    limit = 300_000_000 if kind == "city" else 50_000_000
    started = time.monotonic()
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        dest = Path(tmp) / f"{kind}.mmdb"
        digest = hashlib.sha1(usedforsecurity=False)
        with (
            download(link.group()) as response,
            gzip.GzipFile(fileobj=response) as stream,
            dest.open("xb") as file,
        ):
            while block := stream.read(256 * 1024):
                # Overall deadline: a trickling server must not hold the
                # refresh lock (and the daemon thread) indefinitely.
                if time.monotonic() - started > 180:
                    raise ValueError("Database download timed out")
                limit -= len(block)
                if limit < 0:
                    raise ValueError("Database too large")
                file.write(block)
                digest.update(block)
        if digest.hexdigest() != expected[-1]:
            raise ValueError("Incomplete database")
        with maxminddb.open_database(str(dest)) as reader, ExitStack() as stack:
            meta = reader.metadata()
            _, old = database(stack, folder, kind)
            if (
                not meta.database_type.lower().startswith("dbip-" + kind + "-lite")
                or not reader.get("8.8.8.8")
                or not reader.get("2606:4700:4700::1111")
            ):
                raise ValueError("Unexpected MMDB")
            if (
                old
                and datetime.fromtimestamp(meta.build_epoch, UTC).date().isoformat()
                <= old
            ):
                return
        dest.replace(folder / dest.name)


def update_if_due(folder):
    if not LOCK.acquire(blocking=False):
        return
    try:
        month = datetime.now(UTC).strftime("%Y-%m")
        for kind in KINDS:
            with ExitStack() as stack:
                _, date = database(stack, folder, kind)
            if date and date.startswith(month):
                continue
            folder.mkdir(exist_ok=True, parents=True)
            mark = folder / f"{kind}.check"
            if mark.exists() and time.time() - mark.stat().st_mtime < 86400:
                continue
            mark.touch()
            try:
                refresh(folder, kind)
            except (
                ValueError,
                OSError,
                EOFError,
                HTTPException,
                maxminddb.InvalidDatabaseError,
            ):
                continue
    except OSError:
        return
    finally:
        LOCK.release()
