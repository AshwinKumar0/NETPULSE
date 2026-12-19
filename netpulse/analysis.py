"""Summarize measurements without treating missing evidence as zero."""

from statistics import mean, median, pstdev


def summarize(rows):
    reply = miss = burst = longest = bounded = 0
    changes = []
    rtts = []
    previous = None
    last_attempt = None
    for row in rows:
        attempt = row["detail"].get("attempt")
        if last_attempt is not None and attempt != last_attempt + 1:
            previous = None
            burst = 0
        last_attempt = attempt
        if row["outcome"] == "timeout" and row["detail"].get("reason") == "no_reply":
            miss += 1
            burst += 1
            longest = max(longest, burst)
        else:
            burst = 0
        if row["outcome"] != "observed":
            previous = None
            continue
        reply += 1
        value = row["duration_us"]
        if value is not None:
            rtts.append(value)
            if previous is not None:
                changes.append(abs(value - previous))
        elif row["detail"].get("below_ms") is not None:
            # A "<1 ms" Windows reply proves a reply arrived but not an exact
            # RTT. Count it separately; it stays out of exact-RTT statistics.
            bounded += 1
        previous = value
    return {
        "sent": len(rows),
        "replies": reply,
        "bounded": bounded,
        "missed": miss,
        "excluded": len(rows) - reply - miss,
        "nonresponse_pct": round(100 * miss / (reply + miss), 2)
        if reply + miss
        else None,
        "longest_burst": longest,
        "min_us": min(rtts) if rtts else None,
        "mean_us": round(mean(rtts)) if rtts else None,
        "median_us": median(rtts) if rtts else None,
        "max_us": max(rtts) if rtts else None,
        "std_us": round(pstdev(rtts)) if len(rtts) > 1 else None,
        "variation_us": round(mean(changes)) if changes else None,
        "pairs": len(changes),
    }


def assessments(rows):
    """Yield scope, confidence, verdict, explanation, next step, supporting observations."""
    system = next((r for r in rows if r["method"] == "dns"), None)
    direct = [
        r
        for r in rows
        if r["method"] == "dns_record"
        and r.get("outcome", "observed") == "observed"
        and r["detail"].get("answers")
    ]
    # Every observed direct response, including valid negative answers and
    # resolver error rcodes. An empty answer list is not missing evidence
    # when the resolver actually answered NODATA/NXDOMAIN/SERVFAIL.
    responses = [
        r
        for r in rows
        if r["method"] == "dns_record" and r.get("outcome", "observed") == "observed"
    ]
    if (
        system
        and system["outcome"] in ("error", "timeout")
        and not any(
            r["method"] == "dns_retry" and r["outcome"] == "observed" for r in rows
        )
    ):
        negative = [r for r in responses if r["detail"].get("rcode") == "NXDOMAIN"]
        failing = [r for r in responses if r["detail"].get("rcode") == "SERVFAIL"]
        if negative and not direct:
            kinds = sorted({r["detail"].get("record_type") for r in negative} - {None})
            yield (
                "Name resolution",
                "medium",
                "inconclusive",
                "Windows resolution failed and a direct resolver returned "
                f"NXDOMAIN{' for ' + ', '.join(kinds) if kinds else ''}, "
                "so the name may not exist.",
                "Verify the spelling and delegation with the domain owner "
                "before changing resolver settings.",
                [system, *negative],
            )
        elif failing and not direct:
            yield (
                "Name resolution",
                "low",
                "inconclusive",
                "Windows resolution failed and a direct resolver returned SERVFAIL.",
                "Compare Windows resolver policy and DNS availability before testing HTTPS.",
                [system, *failing],
            )
        else:
            yield (
                "Name resolution",
                "medium" if direct else "low",
                "inconclusive",
                "Windows resolution failed."
                + (" Direct DNS returned addresses." if direct else ""),
                "Compare Windows resolver policy and DNS availability before testing HTTPS.",
                [system, *direct],
            )
    for kind in ("A", "AAAA"):
        matched = [
            r
            for r in responses
            if r["detail"].get("record_type") == kind
            and (r["detail"].get("answers") or r["detail"].get("rcode") in ("NODATA", "NXDOMAIN"))
        ]
        if len({frozenset(r["detail"].get("answers") or []) for r in matched}) > 1:
            yield (
                "DNS comparison",
                "low",
                "unrated",
                f"{kind} answers differed across queries.",
                "CDN selection can vary. Compare delivery performance before attributing a fault.",
                matched,
            )
        failing = [
            r
            for r in responses
            if r["detail"].get("record_type") == kind
            and r["detail"].get("rcode") in ("SERVFAIL", "REFUSED")
        ]
        working = [
            r
            for r in responses
            if r["detail"].get("record_type") == kind and r["detail"].get("answers")
        ]
        if failing and working:
            yield (
                "DNS comparison",
                "low",
                "unrated",
                f"A direct resolver returned {failing[0]['detail']['rcode']} for {kind} "
                "while another returned addresses.",
                "This is a resolver-specific failure. System resolution and "
                "HTTPS were tested separately, so it alone does not establish "
                "a target DNS fault.",
                [*failing, *working],
            )
    for web in (r for r in rows if r["method"] == "https"):
        if any(
            r["method"] == "https_retry"
            and r["remote_ip"] == web["remote_ip"]
            and r["outcome"] == "observed"
            for r in rows
        ):
            continue
        data = web["detail"]
        pings = [
            r
            for r in rows
            if r["method"] == "icmp" and r["remote_ip"] == web["remote_ip"]
        ]
        if data.get("reason") == "certificate_validation":
            yield (
                "TLS",
                "high",
                "bad",
                "Certificate validation prevented HTTPS access.",
                "Check the hostname, system time and trust chain.",
                [web],
            )
        elif data.get("reason") == "connection_failed" and any(
            p["outcome"] == "observed" for p in pings
        ):
            yield (
                "Connection",
                "medium",
                "inconclusive",
                "ICMP replied but the HTTPS connection failed.",
                "Compare service availability and proxy requirements. This does not isolate a network fault.",
                [web, *pings],
            )
        elif data.get("status") and any(
            p["detail"].get("reason") == "no_reply" for p in pings
        ):
            yield (
                "Protocol comparison",
                "low",
                "unrated",
                "HTTPS responded despite missed ICMP replies.",
                "ICMP filtering or rate limits are possible. Verify with repeated service measurements.",
                [web, *pings],
            )
        if data.get("status") and 500 <= data["status"] < 600:
            yield (
                "HTTP",
                "medium",
                "warning",
                "A responder returned a server error.",
                "Compare with another endpoint. The responder could be an intermediary.",
                [web],
            )
    for route in (
        r for r in rows if r["method"] == "route" and r["outcome"] == "observed"
    ):
        if route["detail"].get("reached") is False:
            yield (
                "Path",
                "low",
                "inconclusive",
                "The trace stopped before a destination reply.",
                "Check endpoint measurements. A missing hop cannot identify a faulty operator.",
                [route],
            )
