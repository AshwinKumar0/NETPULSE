"""Read-only presentation of a target and reference, including older reports."""

REDIRECTS = {301, 302, 303, 307, 308}


def usable(row):
    d = row["detail"]
    return (
        row["outcome"] == "observed"
        and 200 <= (d.get("status") or 0) < 300
        and d.get("tls_verified") is True
        and d.get("request") == "HEAD /"
        and d.get("proxy") == "direct"
    )


def limitation(target, ref):
    """Explain the first concrete reason this pair cannot serve as a control."""
    status = ref["detail"].get("status")
    if status in REDIRECTS:
        return (
            f"The reference sent a redirect (HTTP {status}).",
            "The destination was not tested. A new check follows HTTP 301 and 302 automatically.",
        )
    if status == 405:
        return (
            "The reference refused the check (HTTP 405).",
            "Run a new check to retry automatically with GET.",
        )
    if not status:
        return (
            "No HTTP response was recorded for the reference.",
            "Check the reference address and connection, or choose another working site.",
        )
    if not 200 <= status < 300:
        return (
            f"The reference returned HTTP {status}.",
            "Use a reference that responds directly with a success code (200–299).",
        )
    if ref["outcome"] != "observed" or not ref["detail"].get("tls_verified"):
        return (
            "The reference check could not verify a secure response.",
            "Check the certificate and retry before comparing.",
        )
    if not ref["remote_ip"] or not target["remote_ip"]:
        return (
            "An IP address is missing.",
            "Run the check again to confirm the two addresses.",
        )
    if ref["remote_ip"] == target["remote_ip"]:
        return (
            "Both names reached the same IP address.",
            "Choose a reference hosted at a different address.",
        )
    if not target["adapter"] or not ref["adapter"]:
        return (
            "The network connection could not be identified for both sites.",
            "Repeat the check on one active network connection.",
        )
    if ref["adapter"] != target["adapter"]:
        return (
            "The sites used different network connections.",
            "Repeat the check with both requests on the same connection.",
        )
    if not usable(ref):
        return (
            "The two requests used different test settings.",
            "Repeat both measurements with the same settings.",
        )
    return None


def response(row, dns):
    if not row:
        if dns and dns["outcome"] in ("error", "timeout"):
            return "Name lookup failed"
        return "No result"
    if row.get("outcome") in ("skipped", "unavailable", "cancelled"):
        return row["outcome"].capitalize()
    status = row["detail"].get("status")
    if not status:
        if row["outcome"] == "timeout":
            return "Timed out"
        if row["outcome"] in ("skipped", "unavailable"):
            return "Not tested"
        if row["detail"].get("reason") == "certificate_validation":
            return "Certificate error"
        return "No HTTP reply"
    if status in REDIRECTS:
        return "Redirected"
    if 200 <= status < 300:
        return (
            "Success"
            if row["outcome"] == "observed"
            and row["detail"].get("tls_verified") is not False
            else "Incomplete"
        )
    if 500 <= status < 600:
        return "Server error"
    return {
        401: "Sign-in required",
        403: "Access denied",
        404: "Not found",
        405: "Method refused",
        429: "Too many requests",
    }.get(status, "HTTP response")


FOLLOW_ERRORS = {
    "redirect_loop": "Redirect loop",
    "redirect_limit": "Redirect limit reached",
    "missing_location": "No redirect address",
    "blocked_destination": "Redirect blocked",
    "lookup_failed": "Name lookup failed",
    "no_public_address": "No public address for this IP version",
    "request_timeout": "Timed out",
    "command_timeout": "Timed out",
    "certificate_validation": "Certificate error",
    "tls_negotiation": "Secure connection failed",
    "connection_failed": "Connection failed",
    "interrupted": "Check stopped",
}


def final_response(row, dns=None):
    """Keep the first response intact. Never infer a destination result from an old run."""
    original = row["detail"] if row else {}
    follow = original.get("follow_up")
    if follow:
        steps = follow.get("steps") or []
        status = follow.get("final_status")
        if status and steps and steps[-1].get("status") == status:
            last = steps[-1]
            return {
                "status": status,
                "hostname": last.get("hostname"),
                "method": last.get("method"),
                "text": response(
                    {"detail": last, "outcome": last.get("outcome", "unavailable")},
                    None,
                ),
            }
        return {
            "status": None,
            "text": FOLLOW_ERRORS.get(follow.get("stop_reason"), "No final reply"),
        }
    if original.get("status") in (301, 302, 405):
        return {"status": None, "text": "Not checked in this run"}
    return {
        "status": original.get("status"),
        "text": response(row, dns),
        "method": "HEAD" if row else None,
    }


def follow_finding(row):
    d = row["detail"]
    follow = d["follow_up"]
    parts = [f"HEAD returned HTTP {d['status']}"]
    for step in follow.get("steps") or []:
        if step.get("status"):
            parts.append(
                f"{step.get('method', 'Request')} at {step.get('hostname', 'unknown host')} returned HTTP {step['status']}"
            )
    text = ". ".join(parts) + "."
    status = final_response(row)["status"]
    if not status:
        problem = final_response(row)["text"]
        return (
            "inconclusive",
            text,
            f"{problem}. Open the site in a browser to check where it leads.",
        )
    if 200 <= status < 300 and final_response(row)["text"] != "Success":
        return (
            "inconclusive",
            text,
            "A status was recorded but the final request was incomplete.",
        )
    if 200 <= status < 300:
        return (
            "good",
            text,
            "The final request succeeded. NetPulse did not load the full page.",
        )
    if status == 405:
        return (
            "unrated",
            text,
            "The site also refused GET. Check whether the site restricts automated requests.",
        )
    if status in REDIRECTS:
        return "unrated", text, "NetPulse automatically follows only HTTP 301 and 302."
    return (
        "unrated",
        text,
        "The final server replied with an unsuccessful status. Check the site in a browser.",
    )


def follow_comparison(target, ref):
    """Explain final reachability separately from the initial HEAD timings."""
    rows = (target, ref)
    results = [final_response(r) for r in rows]
    success = [r["text"] == "Success" for r in results]
    for side, r in zip(("Target", "Reference"), results, strict=True):
        if not r["status"] or r["text"] in (
            "Incomplete",
            "Unavailable",
            "Skipped",
            "Cancelled",
        ):
            return (
                "Limited",
                f"{side} check incomplete. {r['text']}.",
                "Check the address in a browser. The original response alone cannot confirm final access.",
            )
    if not all(success):
        title = (
            "Only the target returned a successful final response."
            if success[0]
            else "Only the reference returned a successful final response."
            if success[1]
            else "Neither site returned a successful final response."
        )
        return (
            "Investigate",
            title,
            "Check the final HTTP codes below. A server can respond and still refuse a request.",
        )
    steps = [
        s for row in rows for s in row["detail"].get("follow_up", {}).get("steps", [])
    ]
    used_get = any(s.get("method") == "GET" for s in steps)
    redirected = any(row["detail"].get("status") in (301, 302) for row in rows) or any(
        s.get("status") in (301, 302) for s in steps
    )
    actions = []
    if redirected:
        actions.append("followed a redirect")
    if used_get:
        actions.append("retried with GET after HEAD was refused")
    explanation = "NetPulse " + " and ".join(actions) + ". "
    title = "Both sites returned successful final responses."
    final_ips = [
        (r["detail"].get("follow_up", {}).get("steps") or [{"ip": r["remote_ip"]}])[
            -1
        ].get("ip")
        for r in rows
    ]
    adapters = {row["adapter"] for row in rows} | {s.get("adapter") for s in steps}
    if not all([target["remote_ip"], ref["remote_ip"], *final_ips]):
        return (
            "Limited",
            title,
            "Cannot confirm separate endpoints without recorded addresses.",
        )
    if target["remote_ip"] == ref["remote_ip"] or final_ips[0] == final_ips[1]:
        return (
            "Limited",
            title,
            explanation
            + "The sites shared an IP address. Use a separate site for an independent check.",
        )
    if not all(adapters) or len(adapters) != 1 or not all(final_ips):
        return (
            "Limited",
            title,
            explanation
            + "NetPulse could not confirm one shared network adapter for all requests.",
        )
    return (
        "Follow-up complete",
        title,
        explanation
        + "The bars compare the first requests only. Extra steps make total times unsuitable for a speed comparison.",
    )


def explain(target, ref, a, b, family, report):
    state = report["state"]
    if state == "running":
        return (
            "In progress",
            "Collecting responses",
            "The comparison will update when the check finishes.",
        )
    if state != "complete":
        return (
            "Incomplete",
            "This check did not finish.",
            "Run it again for a complete comparison.",
        )
    if not target or not ref:
        if "Name lookup failed" in (a, b):
            side = (
                "Both sites"
                if a == b
                else "The target"
                if a == "Name lookup failed"
                else "The reference"
            )
            return (
                "Limited",
                f"{side} failed the name lookup.",
                "Check the spelling and DNS settings, then try again.",
            )
        scope = f" over IPv{family}" if family else ""
        return (
            "Limited",
            f"Both sites need a result{scope}.",
            "Check that both hostnames have an address for this IP version.",
        )
    if any(
        result in ("Skipped", "Unavailable", "Cancelled", "Incomplete")
        for result in (a, b)
    ):
        return (
            "Limited",
            f"Target: {a}. Reference: {b}.",
            "Both checks need completed responses before comparing timings.",
        )
    if target["detail"].get("follow_up") or ref["detail"].get("follow_up"):
        return follow_comparison(target, ref)
    if a == b == "Method refused":
        return (
            "Limited",
            "Both sites replied but refused this type of check.",
            "This saved run checked headers only (HEAD). Run a new check to retry automatically with GET.",
        )
    if "Redirected" in (a, b):
        if any(r["detail"].get("status") in (303, 307, 308) for r in (target, ref)):
            return (
                "Limited",
                "A site requested another redirect.",
                "NetPulse automatically follows only HTTP 301 and 302. Check the destination in a browser.",
            )
        name = (
            report["context"]["reference"] if b == "Redirected" else report["hostname"]
        )
        who = "Both sites redirected" if a == b else f"{name} sent a redirect"
        prefix = (
            "Both sites replied. "
            if a != b and all(o["detail"].get("status") for o in (target, ref))
            else ""
        )
        return (
            "Limited",
            prefix + who + ".",
            "The destination was not tested in this run. Run a new check to follow HTTP 301 or 302 automatically.",
        )
    if "Method refused" in (a, b):
        return (
            "Limited",
            "A site refused the original HEAD request.",
            "Run the comparison again to retry automatically with GET.",
        )
    if issue := limitation(target, ref):
        return ("Limited", *issue)
    if a != "Success":
        return (
            "Investigate",
            "The reference succeeded. The target did not.",
            "Read the target response below and try opening the target in a browser. A working reference alone cannot identify the cause.",
        )
    if not usable(target):
        return (
            "Limited",
            "The target response could not be verified under the same conditions.",
            "Repeat both checks before comparing times.",
        )
    return (
        "Direct replies",
        "Both sites responded successfully.",
        "Compare each step below. A slower reply on one check alone does not prove a network fault.",
    )


def comparison_rows(report):
    ref = report["context"].get("reference")
    if not ref:
        return []
    rows = report["observation"]

    def last(method, family=None):
        return next(
            (
                o
                for o in reversed(rows)
                if o["method"] == method and o["family"] == family
            ),
            None,
        )

    dns = last("dns_retry") or last("dns")
    ref_dns = last("reference_dns")
    families = sorted(
        {
            o["family"]
            for o in rows
            if o["family"]
            and o["method"] in ("https", "https_retry", "reference_https")
        }
    )
    result = []
    for family in families or [None]:
        retry = last("https_retry", family)
        target = retry or last("https", family)
        reference = last("reference_https", family)
        a = response(target, dns)
        b = response(reference, ref_dns)
        tag, title, advice = explain(target, reference, a, b, family, report)
        if report["state"] == "complete" and (report.get("local") or {}).get("changed"):
            tag = "Limited"
            advice += " The connection changed. Run again before comparing timings."
        result.append(
            {
                "family": family,
                "target_id": target and target["id"],
                "reference_id": reference and reference["id"],
                "target_original": target and target["detail"].get("status"),
                "reference_original": reference and reference["detail"].get("status"),
                "target_response": a,
                "reference_response": b,
                "target_final": final_response(target, dns),
                "reference_final": final_response(reference, ref_dns),
                "label": tag,
                "title": title,
                "advice": advice,
                "retry": bool(retry or last("dns_retry")),
            }
        )
    return result
