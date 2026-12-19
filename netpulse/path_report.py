"""Build reproducible network summaries without treating IP locations as GPS fixes."""

import itertools
import json
import math
from datetime import UTC, datetime
from statistics import median

from .atlas import lookup
from .path_health import assess, pairing, profile


def km(a, b):
    if any(p.get(k) is None for p in (a, b) for k in ("lat", "lon")):
        return None
    y, z = math.radians(a["lat"]), math.radians(b["lat"])
    h = (
        math.sin((y - z) / 2) ** 2
        + math.cos(y)
        * math.cos(z)
        * math.sin(math.radians(a["lon"] - b["lon"]) / 2) ** 2
    )
    return round(12742 * math.asin(math.sqrt(min(1, h))))


def summarize(hops, ip, locations):
    groups = []
    points = []
    prev = None
    rises = []
    for hop in hops:
        addr = hop.get("ip")
        meta = locations.get(addr, {})
        samples = hop.get("samples", [])
        times = [int(t) for t in samples if str(t).isdigit()]
        value = median(times) if times else None
        hop["median"] = value
        hop["missed"] = samples.count("*")
        if addr and meta.get("public"):
            points.append(meta)
        asn = meta.get("asn")
        if not asn:
            prev = None
            continue
        if not prev or asn != prev["asn"]:
            prev = {
                "asn": asn,
                "owner": meta.get("owner"),
                "first": hop["hop"],
                "last": hop["hop"],
                "times": [],
            }
            groups.append(prev)
        prev["last"] = hop["hop"]
        if value is not None:
            prev["times"].append(value)
    for g in groups:
        times = g.pop("times")
        g["median"] = median(times) if times else None
    for a, b in itertools.pairwise(hops):
        if (
            a["median"] is not None
            and b["median"] is not None
            and b["hop"] == a["hop"] + 1
        ):
            diff = b["median"] - a["median"]
            if diff > 0:
                rises.append((diff, b["hop"]))
    end = locations.get(ip, {})
    source = points[0] if points and points[0]["ip"] != ip else {}
    countries = list(dict.fromkeys(p["country"] for p in points if p.get("country")))
    scope = "Unknown"
    if source.get("country") and end.get("country"):
        scope = (
            "International estimate"
            if len({*countries, end["country"]}) > 1
            else "Domestic estimate"
        )
    result = {
        "groups": groups,
        "source": source.get("ip"),
        "countries": countries,
        "scope": scope,
        # A precise-looking distance from a Low-confidence (CDN/edge) pin
        # would overstate the estimate; omit it until confidence improves.
        "distance": None if end.get("confidence") == "Low" else km(source, end),
        "hops": hops,
    }
    if rises:
        rise, hop = max(rises)
        result["rise"] = (
            f"Largest increase in median round-trip time was {rise:g} ms at hop {hop}. Compare later hops and the destination before escalating."
        )
    if source.get("asn") and len(groups) > 1:
        following = groups[1]
        if (
            following["asn"] != groups[0]["asn"]
            and following["first"] == groups[0]["last"] + 1
        ):
            result["next_asn"] = following["asn"]
    return result


def prior_paths(db, run):
    history = {}
    for row in db.execute(
        """SELECT r.started_ms,json_extract(r.context,'$.network.paths') AS paths
    FROM run r JOIN run_target t ON t.run_id=r.id
    WHERE COALESCE(json_extract(r.context,'$.local.changed'),0)=0 AND r.probe_id=? AND t.hostname=? AND r.mode=? AND r.state='complete'
    AND r.ended_ms<=? AND r.id!=? ORDER BY r.started_ms DESC LIMIT 30""",
        (run["probe_id"], run["hostname"], run["mode"], run["started_ms"], run["id"]),
    ):
        if row["paths"]:
            for p in json.loads(row["paths"]):
                history.setdefault((p["side"], p["host"], p["family"]), []).append(
                    (row["started_ms"], p)
                )
    return history


def compare_history(path, past, loc, online):
    if not past:
        return
    time, old = past[0]
    notes = []
    if old["ip"] != path["ip"]:
        notes.append("Destination IP changed")
    for key, label in [
        ("asn", "Network"),
        ("country", "Country estimate"),
        ("city", "City estimate"),
    ]:
        before = old.get(key)
        now = loc.get(key)
        if before and now and before != now:
            notes.append(f"{label} changed from {before} to {now}")
    if old.get("adapter") and path.get("adapter") and old["adapter"] != path["adapter"]:
        notes.append("Network adapter changed")
    prev = old.get("origins")
    if prev and online.get("origins") and set(prev) != set(online["origins"]):
        notes.append("BGP origin changed")
    seq = [g["asn"] for g in path["groups"]]
    earlier = [
        (when, [g["asn"] for g in p["groups"]])
        for when, p in past
        if p["ip"] == path["ip"]
        and p.get("adapter") == path.get("adapter")
        and p["groups"]
        and p.get("reached")
        and path.get("reached")
    ]
    if earlier and seq:
        when, prior = earlier[0]
        path["prior_route"] = {"time": when, "sequence": prior}
        path["changes"] = sum(
            a != b
            for a, b in zip(
                [seq] + [s for _, s in earlier], [s for _, s in earlier], strict=False
            )
        )
        path["comparisons"] = len(earlier)
        if prior != seq:
            notes.append(
                "Visible ASN path changed. Missing replies can also change this list"
            )
    path["history"] = {"time": time, "notes": notes, "previous_ip": old["ip"]}


def build(db, run, folder, verification=None):
    ips = []
    selected = {}
    routes = {}
    for o in run["observation"]:
        ip = o["remote_ip"]
        d = o["detail"]
        if ip:
            ips.append(ip)
        ips.extend(d.get("answers") or [])
        ips.extend(
            s["ip"] for s in d.get("follow_up", {}).get("steps", []) if s.get("ip")
        )
        if not ip or not o["family"]:
            continue
        side = "Reference" if o["method"].startswith("reference_") else "Target"
        key = (side, o["family"], ip)
        if o["method"] in ("https", "https_retry", "reference_https"):
            selected[key] = d
        if o["method"] in ("route", "reference_route"):
            routes[key] = d
            selected.setdefault(key, {})
            ips.extend(h.get("ip") for h in d.get("hops", []))
    report = lookup(folder, ips)
    loc = report["locations"]
    report.update(paths=[], verification=verification, notes=[])
    local = run.get("local") or run["context"].get("local", {})
    history = {} if local.get("changed") else prior_paths(db, run)
    for (side, family, ip), d in sorted(
        selected.items(), key=lambda x: (x[0][1], x[0][0] != "Target")
    ):
        route = routes.get((side, family, ip), {})
        host = run["hostname"] if side == "Target" else run["context"].get("reference")
        online = (verification or {}).get("results", {}).get(ip, {})
        path = summarize([dict(h) for h in route.get("hops", [])], ip, loc)
        follow = d.get("follow_up", {})
        final = follow.get("steps") or []
        item = loc.get(ip, {})
        path.update(
            side=side,
            family=family,
            ip=ip,
            host=host,
            asn=item.get("asn"),
            country=item.get("country"),
            city=item.get("city"),
            reached=route.get("reached"),
            trace_error=route.get("reason"),
            web_error=d.get("reason"),
            status=d.get("status"),
            final_status=follow.get("final_status")
            if follow or d.get("status") in (301, 302, 405)
            else d.get("status"),
            final_ip=final[-1].get("ip") if final else None,
            origins=online.get("origins"),
            adapter=next(
                (
                    o["adapter"]
                    for o in reversed(run["observation"])
                    if o["remote_ip"] == ip
                    and o["adapter"]
                    and o["method"]
                    in (
                        ("reference_https",)
                        if side == "Reference"
                        else ("https", "https_retry")
                    )
                ),
                None,
            ),
        )
        if not path["adapter"] and not local.get("changed"):
            for candidate in local.get("paths", []):
                before = candidate.get("before")
                if (
                    candidate["side"] == side
                    and candidate["ip"] == ip
                    and before
                    and before == candidate.get("after")
                ):
                    path["adapter"] = before.get("adapter")
                    path["adapter_estimated"] = True
                    break
        compare_history(path, history.get((side, host, family)), item, online)
        if run["mode"] == "deep":
            profile(path, run["observation"], history.get((side, host, family), []))
        report["paths"].append(path)
        if (
            online.get("country")
            and item.get("country")
            and online["country"] != item["country"]
        ):
            item["confidence"] = "Low"
            report["notes"].append(
                f"{side} IPv{family} country estimates disagree. Do not rely on the city or distance."
            )
        if (
            online.get("origins")
            and item.get("asn")
            and item["asn"] not in online["origins"]
        ):
            report["notes"].append(
                f"{side} IPv{family} has a different live BGP origin. Check the database dates and repeat the test."
            )
        if str(online.get("rpki", "")).lower().startswith("invalid"):
            report["notes"].append(
                f"{side} IPv{family} has an invalid route origin in RIPEstat. Ask the network operator to verify the announcement."
            )
    for family in (4, 6):
        pair = [p for p in report["paths"] if p["family"] == family]
        if run["mode"] == "deep":
            for path in pair:
                peer = next((p for p in pair if p["side"] != path["side"]), None)
                path["assessment"] = assess(path, peer, local)
                if peer and not local.get("changed"):
                    path["pairing"] = pairing(path, peer)
        if len(pair) == 2 and all(p["asn"] for p in pair):
            a, b = pair
            sentence = (
                "Both sites use the same ASN. Try another reference for a more independent test."
                if a["asn"] == b["asn"]
                else "The sites use different ASNs. They may still share part of the route."
            )
            if a["country"] and b["country"]:
                sentence += " Country estimates " + (
                    "match." if a["country"] == b["country"] else "differ."
                )
            report["notes"].append(f"IPv{family} · {sentence}")
    for side in ("Target", "Reference"):
        countries = {
            p["country"] for p in report["paths"] if p["side"] == side and p["country"]
        }
        if len(countries) > 1:
            report["notes"].append(
                f"{side} IPv4 and IPv6 have different country estimates. Compare their actual response times."
            )
    if any(loc[p["ip"]].get("edge") for p in report["paths"]):
        report["notes"].append(
            "A cloud or CDN address may use Anycast. One IP can serve many cities. The pin may differ from the server you reached."
        )
    return report


def escalation(report):
    stamp = datetime.fromtimestamp(report["started_ms"] / 1000, UTC).isoformat()
    lines = [
        f"NetPulse network support report · {stamp}",
        f"{report['hostname']} · {report['mode']} · {report['state']}",
        "Please review connectivity to the destinations below at the recorded time.",
        "",
    ]
    if local := report.get("local"):
        lines.append("Local connection · " + local["title"])
        for g in local["gateways"]:
            lines.append(
                f"IPv{g['family']} gateway · {g['replies']} replies, {g['missed']} missed, {g['excluded']} excluded"
            )
        lines.extend(local["notes"])
        lines.append("")
    for o in report["observation"]:
        d = o["detail"]
        if o["method"] == "speed":
            lines.append(
                "Speed sample · speed.cloudflare.com · "
                + (d.get("reason") or "complete")
            )
            for direction in ("download", "upload"):
                item = d.get(direction, {})
                if item.get("mbps") is not None:
                    lines.append(
                        f"{direction} {item['mbps']} Mbps · idle {d.get('idle_ms')} ms · loaded {item['loaded_ms']} ms · {item['samples']} timed replies · approximate cap {d['rate_mbps']} Mbps".replace(
                            "None ms", "unavailable"
                        )
                    )
        if o["method"] == "dns_record":
            lines.append(
                f"DNS {d.get('record_type', '')} · {d.get('transport', '')} · {d.get('rcode') or d.get('reason')}"
            )
        if o["method"] in ("https", "reference_https", "https_retry"):
            for entry in [d, *d.get("follow_up", {}).get("steps", [])]:
                cert = entry.get("certificate")
                if cert:
                    lines.append(
                        f"TLS {entry.get('hostname', '')} · {cert['state']} · expires {cert['end']} · issuer {cert['issuer']}"
                    )
    network = report["network"]
    for path in network["paths"]:
        loc = network["locations"][path["ip"]]
        # A non-public destination (internal name) stays local too.
        shown_ip = (
            "local / withheld" if loc.get("public") is False else path["ip"]
        )
        lines.extend(
            [
                f"{path['side']} · {path['host']} · IPv{path['family']} · {shown_ip}",
                # The adapter name is local-device information and is not
                # needed by a provider; record only that an adapter was (or
                # was not) identified, and how it was determined.
                f"AS{path['asn'] or '?'} · {loc.get('owner') or 'Unknown network'} · {'Adapter identified (route estimate)' if path.get('adapter_estimated') else 'Adapter identified' if path.get('adapter') else 'Adapter unknown'}",
                f"Original HTTP {path['status'] or 'unavailable'} · Final HTTP {path['final_status'] or 'unavailable'}",
            ]
        )
        if advice := path.get("assessment"):
            ping = path["ping"]
            lines.extend(
                [
                    f"{advice['title']} · {advice['confidence']} confidence",
                    advice["action"],
                    path["trend"],
                ]
            )
            if path.get("pairing"):
                lines.append(path["pairing"])
            lines.append(
                f"Ping replies {ping['replies']} · missed {ping['missed']} · excluded {ping['excluded']} · median (µs) {ping['median_us'] if ping['median_us'] is not None else 'unknown'} · mean successive variation (µs) {ping['variation_us'] if ping['variation_us'] is not None else 'unknown'}"
            )
        for stats in [] if advice else report.get("icmp_summary", []):
            if stats["ip"] == path["ip"] and path["side"] == "Target":
                lines.append(
                    f"Ping replies {stats['replies']} · missed {stats['missed']} · excluded {stats['excluded']} · median {(str(stats['median_us'] / 1000) + ' ms') if stats['median_us'] is not None else 'unavailable'}"
                )
        for hop in path["hops"]:
            rec = network["locations"].get(hop.get("ip"), {})
            address = (
                hop["ip"]
                if rec.get("public")
                else "local / withheld"
                if hop.get("ip")
                else "no reply"
            )
            lines.append(
                f"Hop {hop['hop']}  {address}  AS{rec.get('asn') or '?'}  {' / '.join(hop['samples'])} ms  {hop.get('note', '')}"
            )
        if path.get("source"):
            lines.append(
                f"First visible public network · {network['locations'][path['source']].get('owner') or 'unknown'}"
            )
        if path.get("trace_error"):
            lines.append("Trace · " + path["trace_error"].replace("_", " "))
        if path.get("rise"):
            lines.append(path["rise"])
        lines.extend(path.get("history", {}).get("notes", []))
        online = (network.get("verification") or {}).get("results", {}).get(path["ip"])
        if online:
            # Whitelist fields instead of dumping the whole result object:
            # future RIPEstat fields must not leak into the provider report
            # by accident. Abuse contacts are public registry contacts for
            # the destination network and are kept, labelled as such.
            shown = {
                key: online[key]
                for key in (
                    "prefix",
                    "origins",
                    "rpki",
                    "visibility",
                    "announcements",
                    "withdrawals",
                    "neighbours",
                    "adjacent",
                    "registry",
                    "abuse",
                    "country",
                    "city",
                )
                if key in online
            }
            if shown:
                lines.append(
                    "RIPEstat " + json.dumps(shown, ensure_ascii=False, sort_keys=True)
                )
        lines.append("")
    lines.extend(network["notes"])
    lines.extend(
        f["explanation"] for f in report.get("finding", []) if f["scope"] != "Reference"
    )
    lines.append(
        "IP geolocation by DB-IP (https://db-ip.com). Estimated locations and missing traceroute replies cannot identify a faulty operator."
    )
    return "\n".join(lines)
