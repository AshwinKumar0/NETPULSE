"""Evidence at incident confirmation, scoped to a single monitoring round."""

import asyncio
import ipaddress
from collections import Counter

from . import local_check, probes

NETWORK = {"HTTPS connection failed", "Slow ping", "Slow HTTPS", "Missing ping replies"}
DNS = {"DNS lookup failed", "Slow DNS"}


def adapter(p):
    return p.get("adapter") or p.get("route_adapter")


def comparable(p, q):
    if p["issue"] in DNS:
        return True  # Both queried the Windows resolver.
    return bool(
        adapter(p)
        and adapter(p) == adapter(q)
        and p.get("ip")
        and q.get("ip")
        and p["ip"] != q["ip"]
        and (":" in p["ip"]) == (":" in q["ip"])
    )


def phase(p):
    tcp, tls, first = (p.get(k) for k in ("tcp", "tls", "first"))
    if None in (tcp, tls, first) or first < tcp + tls:
        return None
    phases = {
        "TCP connection": tcp,
        "TLS handshake": tls,
        "Wait after TLS until first byte": first - tcp - tls,
    }
    label = max(phases, key=phases.get)
    return f"{label} took {phases[label]:.1f} ms, the largest measured stage."


def explain(host, points, gateway=None):
    p = points[host]
    issue = p["issue"]
    matching = []
    clear = []
    facts = []
    if p.get("evidence"):
        facts.append(p["evidence"])
    if p.get("reason") in (
        "connection_failed",
        "request_timeout",
        "command_timeout",
        "tls_negotiation",
    ):
        facts.append(
            {
                "connection_failed": "The TCP connection failed.",
                "request_timeout": "The HTTPS request timed out.",
                "command_timeout": "The HTTPS check exceeded its time limit.",
                "tls_negotiation": "The TLS handshake failed.",
            }[p["reason"]]
        )
    if p.get("status"):
        facts.append(f"HTTPS returned HTTP {p['status']}.")
    if issue == "Slow HTTPS" and (detail := phase(p)):
        facts.append(detail)
    if p.get("loss") is not None:
        facts.append(f"{p['loss']:g}% of three pings went unanswered.")
    if p.get("route_adapter") and not p.get("adapter"):
        # Do not embed the adapter name: investigation facts are copied into
        # management reports. The locally measured adapter stays in the
        # sample's own reading fields.
        facts.append("Windows route estimate used (no measured adapter).")
    for name, q in points.items():
        if (
            name == host
            or q.get("unknown")
            or abs(q["ts"] - p["ts"]) > 45000
            or not comparable(p, q)
        ):
            continue
        if q.get("issue") == issue and q.get("active") == issue:
            if issue == "HTTPS connection failed" and (
                (p.get("reason") == "tls_negotiation")
                != (q.get("reason") == "tls_negotiation")
            ):
                continue
            matching.append(name)
        elif (
            not q.get("active")
            and not q.get("issue")
            and 200 <= (q.get("status") or 0) < 400
        ):
            metric = {
                "Slow HTTPS": "web",
                "Slow ping": "ping",
                "Slow DNS": "dns",
                "Missing ping replies": "loss",
            }.get(issue)
            if metric and (q.get(metric) is None or q.get("learned", 0) < 8):
                continue
            if issue == "Missing ping replies" and q.get("loss") != 0:
                continue
            clear.append(name)
    if matching:
        facts.append("Same confirmed issue on " + ", ".join(matching) + ".")
    if clear:
        facts.append("Normal response from " + ", ".join(clear) + ".")
    if not clear and not matching:
        facts.append("No comparable site confirmed or ruled out a shared problem.")
    if gateway:
        facts.append(gateway)

    def result(title, confidence, owner, action):
        return {
            "title": title,
            "confidence": confidence,
            "owner": owner,
            "action": action,
            "facts": facts,
            "matching": matching,
            "clear": clear,
        }

    if issue in DNS:
        if matching:
            return result(
                "Several names have a DNS problem",
                "Medium",
                "Network IT",
                "Check the configured DNS servers and VPN. Compare the same names on another device before changing settings.",
            )
        return result(
            "Check this name and its DNS records",
            "Medium" if clear else "Low",
            "DNS administrator",
            "Verify the spelling and compare A and AAAA answers in Standard mode. Ask the domain administrator to check recent record changes.",
        )
    if issue == "Certificate check failed":
        return result(
            "Check shared certificate trust"
            if matching
            else "Certificate validation failed",
            "Medium" if matching else "High",
            "IT security" if matching else "Website administrator",
            "Check the PC clock and HTTPS inspection policy. Compare the issuer, expiry and hostname in Deep mode. Keep verification enabled.",
        )
    if issue == "Server error":
        return result(
            "The web service returned a server error",
            "High",
            "Application support",
            "Share the HTTP status and incident time with the service owner. Check application and reverse proxy logs.",
        )
    if issue == "Missing ping replies":
        return result(
            "Ping replies dropped while HTTPS responded",
            "Medium",
            "Network IT",
            "Check whether ICMP is filtered or rate limited. Compare application performance before escalating packet loss.",
        )
    if p.get("reason") == "tls_negotiation":
        return result(
            "TLS negotiation failed",
            "High",
            "IT security",
            "Check protocol compatibility and HTTPS inspection with IT. Review the TLS handshake in Deep mode.",
        )
    if matching:
        if gateway == "No gateway replies in two attempts.":
            return result(
                "Check the local connection first",
                "Low",
                "Local IT",
                "Check Wi-Fi or the Ethernet cable, then test another device on this network. Routers may ignore ping even while forwarding traffic.",
            )
        return result(
            "A shared network path may be affected",
            "Medium",
            "Network IT",
            "Compare another device on this network and a different connection. Check VPN and firewall changes. If multiple devices fail, share the ISP report with the provider.",
        )
    if clear:
        return result(
            "The issue may be specific to this destination or route",
            "Medium",
            "Service owner",
            "Compare this site from a different connection. Share the incident time and a Deep route comparison with the service owner.",
        )
    return result(
        "The affected network segment is unclear",
        "Low",
        "Network IT",
        "Test a reference site on the same adapter and IP family. Compare gateway and HTTPS responses before escalating.",
    )


async def investigate(points):
    opened = {h: p for h, p in points.items() if p.get("event") and p.get("active")}
    if not opened:
        return {}
    routes = {}
    replies = {}
    if any(p.get("ip") and p["issue"] in NETWORK for p in opened.values()):
        devices = local_check.snapshot()["devices"]
        for host, p in points.items():
            if not p.get("ip") or p.get("issue") not in NETWORK or not p.get("active"):
                continue
            route = local_check.best(p["ip"], devices)
            if (
                not route
                or not route.get("adapter")
                or (p.get("adapter") and p["adapter"] != route["adapter"])
            ):
                continue
            p["route_adapter"] = route["adapter"]
            if host not in opened:
                continue
            raw = route.get("gateway")
            if not raw:
                continue
            try:
                address = ipaddress.ip_address(raw)
            except ValueError:
                continue
            if (
                address.is_unspecified
                or address.is_loopback
                or address.is_multicast
                or address.is_link_local
            ):
                continue
            routes[host] = (route["adapter"], str(address))

        async def probe(key):
            counts = Counter()

            def collect(method, outcome, **d):
                if outcome == "observed":
                    counts["reply"] += 1
                elif d.get("reason") == "no_reply":
                    counts["miss"] += 1

            try:
                await asyncio.wait_for(probes.ping(key[1], collect, 2), 4)
            except (TimeoutError, OSError):
                pass
            if counts["reply"]:
                replies[key] = "The local gateway replied to ping."
            elif counts["miss"] == 2:
                replies[key] = "No gateway replies in two attempts."

        keys = list(dict.fromkeys(routes.values()))[:4]
        for i in range(0, len(keys), 2):
            await asyncio.gather(*(probe(key) for key in keys[i : i + 2]))
    return {h: explain(h, points, replies.get(routes.get(h))) for h in opened}
