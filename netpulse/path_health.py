"""Describe observed paths without inferring forwarding loss from router silence."""

from ipaddress import ip_address

from .analysis import summarize


def _same_ip(a, b):
    try:
        return str(ip_address(a)) == str(ip_address(b))
    except ValueError:
        return a == b


def profile(path, rows, past):
    method = "reference_icmp" if path["side"] == "Reference" else "icmp"
    path["ping"] = summarize(
        [r for r in rows if r["method"] == method and r["remote_ip"] == path["ip"]]
    )
    hops = path["hops"]
    for i, hop in enumerate(hops):
        values = [int(x) for x in hop["samples"] if str(x).isdigit()]
        hop["spread"] = max(values) - min(values) if len(values) > 1 else None
        hop["note"] = "Replies received"
        if hop["missed"]:
            hop["note"] = (
                "Later hops replied"
                if any(h["ip"] for h in hops[i + 1 :])
                else "Missing replies"
            )
        if not i:
            continue
        prev = hops[i - 1]
        if (
            prev["hop"] + 1 != hop["hop"]
            or prev["median"] is None
            or hop["median"] is None
        ):
            continue
        delta = hop["median"] - prev["median"]
        hop["delta"] = delta
        if delta >= 20:
            downstream = [h["median"] for h in hops[i + 1 :] if h["median"] is not None]
            if any(v < prev["median"] + delta / 2 for v in downstream):
                hop["note"] = "Delay drops later"
            elif (
                downstream
                and path["reached"]
                and _same_ip(hops[-1]["ip"], path["ip"])
                and hops[-1]["median"] is not None
            ):
                hop["note"] = "Delay stays higher to destination"
            else:
                hop["note"] = "Rise needs confirmation"
    path["trend"] = "No earlier completed trace to this IP on the same adapter."
    if not path["adapter"] or not path["reached"]:
        path["trend"] = (
            "Comparison needs an identified adapter and a destination reply."
        )
        return
    for stamp, old in past:
        if (
            old["ip"] != path["ip"]
            or old.get("adapter") != path["adapter"]
            or not old.get("reached")
        ):
            continue
        prior = {h["hop"]: h["ip"] for h in old["hops"] if h["ip"]}
        matched = [h for h in hops if h["ip"] and h["hop"] in prior]
        changed = [str(h["hop"]) for h in matched if prior[h["hop"]] != h["ip"]]
        path["previous_time"] = stamp
        path["trend"] = (
            f"Different replies at hops {', '.join(changed)}. Load balancing can change replies."
            if changed
            else "Visible replies match at comparable hops."
            if matched
            else "No shared positions with replies."
        )
        path["trend"] += (
            f" Compared {len(matched)} of {max(len(hops), len(old['hops']))} positions."
        )
        break


def assess(path, peer, local):
    def result(title, confidence, action):
        return {"title": title, "confidence": confidence, "action": action}

    if local.get("changed"):
        return result(
            "Connection changed during this check",
            "Low",
            "Repeat on one stable connection before comparing routes.",
        )
    same = (
        peer
        and path["adapter"]
        and path["adapter"] == peer["adapter"]
        and path.get("family") == peer.get("family")
        and path["ip"] != peer["ip"]
    )
    reason = path["web_error"]
    if reason in ("certificate_validation", "tls_negotiation"):
        return result(
            "Secure connection failed",
            "High",
            "Check the clock and certificate details with IT. Keep certificate verification enabled.",
        )
    if path.get("status") in (301, 302, 405) and not path.get("final_status"):
        return result(
            "Initial HTTP reply only",
            "Low",
            "Inspect the follow-up steps. Final access was not confirmed.",
        )
    if path["final_status"] and path["final_status"] >= 400:
        return result(
            f"Website returned HTTP {path['final_status']}",
            "High",
            "Share the response with the site or access administrator. A server replied.",
        )
    if path["status"]:
        persistent = next(
            (
                h
                for h in path["hops"]
                if h.get("note") == "Delay stays higher to destination"
            ),
            None,
        )
        if persistent:
            return result(
                f"Website replied with a sustained delay increase from hop {persistent['hop']}",
                "Medium",
                "Compare with an earlier trace. If the slowdown repeats across devices, send the ISP report for route review. This pattern alone cannot identify a faulty router.",
            )
        if path["ping"]["missed"] or any(h["missed"] for h in path["hops"]):
            return result(
                "Website replied despite missing probes",
                "High",
                "Routers and servers can limit replies. Repeat during the slowdown before reporting packet loss.",
            )
        return result(
            "Website replied",
            "High",
            "Compare timing with earlier checks if the site still feels slow.",
        )
    if reason not in ("connection_failed", "request_timeout"):
        return result(
            "Insufficient connection evidence",
            "Low",
            "Review the HTTPS result and repeat Deep.",
        )
    if same and peer["status"]:
        return result(
            "Only this destination failed to respond",
            "Medium",
            "Check the site from another connection. Share repeated failures with the site team and ask IT to compare the two routes.",
        )
    if same and peer["web_error"] in ("connection_failed", "request_timeout"):
        gates = [
            g
            for g in local.get("gateways", [])
            if g["family"] == path["family"] and g["adapter"] == path["adapter"]
        ]
        if gates and all(g["missed"] and not g["replies"] for g in gates):
            return result(
                "Check the local connection first",
                "Low",
                "Both sites failed and the gateway did not answer pings. Check Wi-Fi or cable and test a second device with IT.",
            )
        if any(g["replies"] for g in gates):
            return result(
                "Both sites failed while the gateway replied",
                "Medium",
                "Ask IT to check firewall and VPN settings. If several devices fail, send the ISP report to your provider to review upstream connectivity.",
            )
    return result(
        "Connection failed without a matching control",
        "Low",
        "Repeat with a different reference on the same adapter. Check another device before contacting the ISP.",
    )


def pairing(a, b):
    if not a["adapter"] or a["adapter"] != b["adapter"] or a["ip"] == b["ip"]:
        return "Independent comparison unavailable. Use different IPs on one identified adapter."
    other = {h["hop"]: h["ip"] for h in b["hops"] if h["ip"]}
    shared = 0
    for h in a["hops"]:
        if h["ip"] and h["hop"] in other:
            if other[h["hop"]] != h["ip"]:
                return f"First visible difference at hop {h['hop']} after {shared} matching replies. Different destinations often take different paths."
            shared += 1
    return (
        f"{shared} matching hop positions. No difference visible among paired replies."
        if shared
        else "No matching hop positions with replies on both paths."
    )
