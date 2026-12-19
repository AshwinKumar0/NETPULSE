"""Optional RIPEstat verification, limited to public addresses of tested sites."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from http.client import HTTPException
from ipaddress import ip_address, ip_network
from urllib.parse import urlencode

from .atlas import download, public


def request(endpoint, **params):
    query = urlencode(dict(params, sourceapp="netpulse"))
    try:
        with download(
            f"https://stat.ripe.net/data/{endpoint}/data.json?{query}"
        ) as response:
            raw = response.read(2_000_001)
        if len(raw) <= 2_000_000:
            obj = json.loads(raw)
            if isinstance(obj.get("data"), dict):
                return obj["data"]
    except (ValueError, OSError, HTTPException, AttributeError):
        pass
    return {}


def apply(endpoint, d, out):
    """Keep selected fields, never the raw external response."""
    if endpoint == "network-info":
        prefix = ip_network(d["prefix"])
        if ip_address(out["ip"]) in prefix and prefix.prefixlen:
            out["prefix"] = str(prefix)
            out["origins"] = [int(n) for n in d["asns"]][:16]
    elif endpoint == "maxmind-geo-lite":
        place = d["located_resources"][0]["locations"][0]
        out.update(
            country=str(place.get("country") or "")[:2],
            city=str(place.get("city") or "")[:96],
            geo_time=d.get("result_time"),
        )
    elif endpoint == "rpki-validation":
        out["rpki"] = str(d["status"])[:48]
    elif endpoint == "routing-status":
        v = d["visibility"]["v6" if ":" in out["ip"] else "v4"]
        out["visibility"] = (
            f"{int(v['ris_peers_seeing'])} / {int(v['total_ris_peers'])}"
        )
    elif endpoint == "bgp-update-activity" and d.get("updates"):
        out.update(
            announcements=sum(int(u["announcements"]) for u in d["updates"]),
            withdrawals=sum(int(u["withdrawals"]) for u in d["updates"]),
            start=str(d["query_starttime"]),
            end=str(d["query_endtime"]),
        )
    elif endpoint == "asn-neighbours":
        out["neighbours"] = int(d["neighbour_counts"]["unique"])
        out["adjacent"] = [
            int(n["asn"]) for n in d["neighbours"] if n.get("type") == "left"
        ][:6]
    elif endpoint == "abuse-contact-finder":
        out["registry"] = str(d.get("authoritative_rir") or "").upper()[:32]
        out["abuse"] = [str(a)[:160] for a in d["abuse_contacts"][:2]]


async def verify(report):
    ips = list(
        dict.fromkeys(
            o["remote_ip"]
            for o in report["observation"]
            if o["method"] in ("https", "reference_https") and public(o["remote_ip"])
        )
    )[:4]
    results = {ip: {"ip": ip} for ip in ips}
    limit = asyncio.Semaphore(4)
    end = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(days=1)

    async def query(out, endpoint, resource, **options):
        async with limit:
            data = await asyncio.to_thread(
                request, endpoint, resource=resource, **options
            )
        try:
            apply(endpoint, data, out)
        except (
            TypeError,
            ValueError,
            KeyError,
            IndexError,
            AttributeError,
            OverflowError,
        ):
            return

    async def origin(ip, out):
        await query(out, "network-info", ip)
        prefix = out.get("prefix")
        if not prefix:
            return
        tasks = [
            query(out, "routing-status", prefix),
            query(
                out,
                "bgp-update-activity",
                prefix,
                starttime=int(start.timestamp()),
                endtime=int(end.timestamp()),
            ),
        ]
        if len(out.get("origins", [])) == 1:
            asn = out["origins"][0]
            tasks.extend(
                [
                    query(out, "rpki-validation", asn, prefix=prefix),
                    query(out, "asn-neighbours", f"AS{asn}", lod=0),
                ]
            )
        await asyncio.gather(*tasks)

    complete = True
    try:
        async with asyncio.timeout(24):
            await asyncio.gather(
                *(
                    task
                    for ip, out in results.items()
                    for task in (
                        origin(ip, out),
                        query(out, "maxmind-geo-lite", ip),
                        query(out, "abuse-contact-finder", ip),
                    )
                )
            )
    except TimeoutError:
        # Partial results below are whatever finished before the deadline;
        # "complete" distinguishes that from "checked, nothing found".
        complete = False
    return {
        "checked": datetime.now(UTC).isoformat(),
        "complete": complete,
        "results": results,
    }
