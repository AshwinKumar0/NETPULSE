"""v0.3 comparison rules. Keep local history descriptive and explicitly scoped."""

import json
from statistics import median

from .reference import follow_comparison, limitation, usable

WINDOW_MS = 30 * 86_400_000
MAX_HISTORY = 30


def comparison(db, run, web):
    """One sample per earlier complete run. No overlapping, future or retry observations."""
    result = {
        "ip": web["remote_ip"],
        "family": web["family"],
        "adapter": web["adapter"],
        "samples": [],
        "metrics": {},
        "window_days": 30,
    }
    if run["context"].get("local", {}).get("changed"):
        result["reason"] = "The local connection changed during measurement."
        return result
    if any(row["method"] == "dns_retry" for row in run["observation"]):
        result["reason"] = "Excluded because the system lookup needed a retry."
        return result
    if web["detail"].get("follow_up"):
        result["reason"] = (
            "Only direct successful HEAD requests are included in the historical baseline."
        )
        return result
    if not usable(web) or not web["adapter"] or not web["remote_ip"]:
        result["reason"] = "Requires a verified 2xx response on an identified adapter."
        return result
    rows = db.execute(
        """
    SELECT r.id,r.started_ms,o.detail FROM run r
      JOIN run_target t ON t.run_id=r.id
      JOIN observation o ON o.target_id=t.id AND o.run_id=r.id
    WHERE COALESCE(json_extract(r.context,'$.local.changed'),0)=0 AND r.probe_id=? AND t.hostname=? AND r.mode=? AND r.state='complete'
      AND r.started_ms >= ? AND r.ended_ms < ? AND r.zone=?
      AND o.method='https' AND o.family=? AND o.adapter=? AND o.remote_ip=?
      AND o.outcome='observed'
      AND NOT EXISTS (SELECT 1 FROM observation retry WHERE retry.run_id=r.id
                      AND retry.method='dns_retry')
    ORDER BY r.started_ms DESC,r.id DESC""",
        (
            run["probe_id"],
            run["hostname"],
            run["mode"],
            run["started_ms"] - WINDOW_MS,
            run["started_ms"],
            run["zone"],
            web["family"],
            web["adapter"],
            web["remote_ip"],
        ),
    )
    seen = set()
    for row in rows:
        d = json.loads(row["detail"])
        if (
            row["id"] in seen
            or not usable({"detail": d, "outcome": "observed"})
            or d["status"] != web["detail"]["status"]
        ):
            continue
        seen.add(row["id"])
        result["samples"].append(
            {
                "id": row["id"],
                "started_ms": row["started_ms"],
                "ttfb_us": d.get("ttfb_us"),
                "tls_us": d.get("tls_us"),
                "tcp_ready_us": d.get("tcp_ready_us"),
            }
        )
        if len(seen) == MAX_HISTORY:
            break
    result["samples"].reverse()
    for key in ("tcp_ready_us", "tls_us", "ttfb_us"):
        values = [s[key] for s in result["samples"] if s[key] is not None]
        current = web["detail"].get(key)
        if not values or current is None:
            continue
        center = median(values)
        result["metrics"][key] = {
            "median": center,
            "mad": median(abs(x - center) for x in values),
            "current": current,
            "delta": current - center,
            "count": len(values),
        }
    if not result["metrics"]:
        result["reason"] = "No earlier matching measurements in the past 30 days."
    return result


def additional_findings(rows):
    first = next((r for r in rows if r["method"] == "dns"), None)
    retry = next((r for r in rows if r["method"] == "dns_retry"), None)
    if (
        first
        and retry
        and first["outcome"] in ("timeout", "error")
        and retry["outcome"] in ("observed", "timeout", "error")
    ):
        if retry["outcome"] == "observed":
            yield (
                "DNS confirmation",
                "medium",
                "unrated",
                "The system lookup recovered on retry.",
                "Review resolver stability if this recurs. The initial error alone does not establish an outage.",
                [first, retry],
            )
        else:
            yield (
                "DNS confirmation",
                "medium",
                "inconclusive",
                "Both system lookups failed.",
                "Verify the spelling and resolver settings. HTTPS could not be tested.",
                [first, retry],
            )
    active = [r for r in rows if r["method"] == "https"]
    for web in active:
        same = [r for r in rows if r["family"] == web["family"]]
        again = next(
            (
                r
                for r in same
                if r["method"] == "https_retry" and r["remote_ip"] == web["remote_ip"]
            ),
            None,
        )
        target = again or web
        if again and again["outcome"] in ("observed", "timeout", "error"):
            if again["outcome"] == "observed" and again["detail"].get("status"):
                yield (
                    "HTTPS confirmation",
                    "medium",
                    "unrated",
                    "The second attempt reached an HTTP responder.",
                    "Check the returned status. The original transport failure did not persist.",
                    [web, again],
                )
            else:
                yield (
                    "HTTPS confirmation",
                    "medium",
                    "inconclusive",
                    "Neither attempt confirmed an HTTP response.",
                    "Compare another address or connection before assigning responsibility.",
                    [web, again],
                )
        if not web.get("family"):
            continue
        reference = next((r for r in same if r["method"] == "reference_https"), None)
        failure = (
            target["outcome"] in ("error", "timeout")
            or (target["detail"].get("status") or 0) >= 500
        )
        if reference:
            if any(
                item["outcome"] in ("skipped", "cancelled", "unavailable")
                for item in (target, reference)
            ):
                yield (
                    "Reference",
                    "low",
                    "inconclusive",
                    "One or both requests were not completed.",
                    "Check recorded reasons before comparing sites.",
                    [target, reference],
                )
            elif target["detail"].get("follow_up") or reference["detail"].get(
                "follow_up"
            ):
                label, title, advice = follow_comparison(target, reference)
                yield (
                    "Reference",
                    "low" if label == "Limited" else "high",
                    "inconclusive" if label == "Limited" else "unrated",
                    title,
                    advice,
                    [target, reference],
                )
            elif issue := limitation(target, reference):
                yield (
                    "Reference",
                    "low",
                    "inconclusive",
                    *issue,
                    [target, reference],
                )
            elif failure:
                yield (
                    "Reference",
                    "medium",
                    "warning",
                    "The reference succeeded while the target failed.",
                    "Investigate this destination or its path first. A working reference cannot isolate the provider.",
                    [target, reference],
                )
            else:
                yield (
                    "Reference",
                    "high",
                    "unrated",
                    "A separate host responded successfully on the same adapter.",
                    "Compare the recorded timings in context. Different sites have different normal response times.",
                    [target, reference],
                )
        if failure:
            other = next(
                (r for r in active if r["family"] != web["family"] and usable(r)), None
            )
            if other:
                yield (
                    "Address families",
                    "medium",
                    "warning",
                    f"IPv{web['family']} failed while IPv{other['family']} succeeded.",
                    "Compare both addresses and routes. The two families may reach different servers.",
                    [target, other],
                )
