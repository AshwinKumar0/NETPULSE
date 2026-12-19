"""Summaries of measured checks, never an estimate of unobserved uptime."""

import json
import sqlite3
from datetime import datetime
from html import escape
from statistics import median

DAY = 86_400_000


def date(stamp):
    return (
        datetime.fromtimestamp(stamp / 1000)
        .astimezone()
        .strftime("%d %b %Y %H:%M:%S %z")
    )


def summarize(host, rows, stamp, paused):
    known = [
        p
        for p in rows
        if not p.get("unknown") and (p.get("status") or p.get("failure"))
    ]
    clean = sum(
        not p.get("issue")
        and not p.get("timing_unknown")
        and not p.get("failure")
        and 200 <= (p.get("status") or 0) < 400
        for p in known
    )
    last = rows[-1] if rows else {}
    current = not paused and last.get("ts", 0) > stamp - 180000
    active = last.get("active") if current else None
    state = (
        "Paused"
        if paused
        else "No current data"
        if not current or last.get("unknown")
        else active
        or (
            "Confirming"
            if last.get("issue")
            else f"HTTP {last['status']}"
            if (last.get("status") or 0) >= 400
            else "Responding"
        )
    )
    times = [p["web"] for p in known if p.get("web") is not None]
    incidents = []
    opened = None
    previous = None
    for p in rows:
        if opened and p["ts"] - previous > 180000:
            opened["state"] = "Coverage ended"
            opened = None
        if opened and p.get("active") != opened["issue"]:
            recovered = (p.get("event") or "").startswith("Recovered")
            opened.update(
                state="Recovered" if recovered else "Condition changed", end=p["ts"]
            )
            opened = None
        if p.get("active") and not opened:
            opened = {
                "host": host,
                "start": p["ts"],
                "issue": p["active"],
                "state": "Open",
                "evidence": p.get("evidence"),
                "investigation": p.get("investigation"),
                "continued": not p.get("event"),
            }
            incidents.append(opened)
        previous = p["ts"]
    if opened and not current:
        opened["state"] = "Coverage ended"
    trend = [None] * 30
    for sample in rows:
        offset = (stamp - sample["ts"]) // 60000
        if 0 <= offset < 30:
            trend[29 - offset] = sample.get("web")
    return {
        "reading": {
            k: last.get(k)
            for k in (
                "source",
                "gateway",
                "ip",
                "interface",
                "adapter",
                "asn",
                "web",
                "tcp",
                "tls",
                "dns",
                "first",
                "loss",
                "ping",
                "baseline",
                "issue",
            )
        },
        "trend": trend,
        "host": host,
        "state": state,
        "active": active,
        "last": last.get("ts"),
        "status": last.get("status"),
        "score": round(100 * clean / len(known), 1) if len(known) >= 3 else None,
        "clean": clean,
        "known": len(known),
        "unknown": len(rows) - len(known),
        "median": median(times) if times else None,
        "incidents": incidents,
    }


def dashboard(db, hosts, stamp, paused):
    sites = []
    timeline = []
    recurring = []
    events = []
    for host in hosts:
        try:
            recurring_rows = db.execute(
                """
                SELECT json_extract(data,'$.event'),count(*),max(ts)
                FROM samples WHERE host=? AND ts BETWEEN ? AND ?
                  AND json_extract(data,'$.event')=json_extract(data,'$.active')
                GROUP BY json_extract(data,'$.event') HAVING count(*)>=2
                """,
                (host, stamp - 7 * DAY, stamp),
            ).fetchall()
        except sqlite3.Error:
            # A malformed sample row must not brick the dashboard; the
            # per-host rows below skip unreadable samples individually.
            recurring_rows = []
        for label, total, latest in recurring_rows:
            recurring.append(
                {"host": host, "issue": label, "count": total, "last": latest}
            )
        rows = []
        for r in db.execute(
            "SELECT data FROM samples WHERE host=? AND ts BETWEEN ? AND ? ORDER BY ts",
            (host, stamp - DAY, stamp),
        ):
            try:
                value = json.loads(r[0])
            except (ValueError, TypeError):
                continue
            if isinstance(value, dict) and isinstance(value.get("ts"), (int, float)):
                rows.append(value)
        site = summarize(host, rows, stamp, paused)
        for r in [x for x in rows if x.get("event")][-30:] + rows[-1:]:
            if (
                r.get("event")
                and r is rows[-1]
                and events
                and events[-1]["host"] == host
                and events[-1]["time"] == r["ts"]
            ):
                continue
            events.append(
                {
                    "host": host,
                    "time": r["ts"],
                    "warning": bool(r.get("issue")),
                    "message": r.get("event")
                    or r.get("issue")
                    or (
                        "HTTP " + str(r["status"])
                        if r.get("status")
                        else "Incomplete sample"
                    ),
                    "evidence": r.get("evidence"),
                }
            )
        episodes = site.pop("incidents")
        site["incidents"] = len(episodes)
        sites.append(site)
        timeline.extend(episodes)
    scored = [s["score"] for s in sites if s["score"] is not None]
    return {
        "events": sorted(events, key=lambda e: e["time"], reverse=True),
        "generated": stamp,
        "sites": sites,
        "scored": len(scored),
        "score": round(sum(scored) / len(scored), 1) if scored else None,
        "open": sum(bool(s["active"]) for s in sites),
        "recurring": sorted(recurring, key=lambda r: r["count"], reverse=True),
        "timeline": sorted(timeline, key=lambda i: i["start"], reverse=True),
    }


def management(data):
    sites = data["sites"]

    def score(s):
        return str(s["score"]) + "%" if s["score"] is not None else "Learning"

    def cells(values):
        return (
            "<tr>"
            + "".join("<td>" + escape(str(x)) + "</td>" for x in values)
            + "</tr>"
        )

    table = "".join(
        cells(
            [
                s["host"],
                s["state"],
                score(s),
                f"{s['clean']} / {s['known']}",
                s["unknown"],
                s["incidents"],
            ]
        )
        for s in sites
    )
    repeats = "".join(
        cells([r["host"], r["issue"], r["count"], date(r["last"])])
        for r in data["recurring"]
    )
    guidance = "".join(
        cells(
            [
                i["host"],
                date(i["start"]),
                f["title"] + " · " + f["confidence"] + " confidence",
                " ".join(f["facts"]),
                f["owner"] + " · " + f["action"],
            ]
        )
        for i in data["timeline"]
        if (f := i.get("investigation"))
    )
    events = "".join(
        cells(
            [
                i["host"],
                i["issue"],
                ("Already active · " if i["continued"] else "") + date(i["start"]),
                i["state"],
                date(i["end"]) if i.get("end") else "—",
            ]
        )
        for i in data["timeline"]
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
    <title>NetPulse | Management report</title>
    <style>body{{font:16px/1.5 Segoe UI,sans-serif;max-width:1040px;margin:5% auto;padding:0 20px;color:#173146}}h2,b{{color:#006963}}table{{border-collapse:collapse;width:100%;font-size:14px}}th,td{{padding:10px;border-bottom:1px solid #c8dae4;text-align:left;overflow-wrap:anywhere}}th{{background:#edf6fa}}tr{{break-inside:avoid}}</style>
    <b>NETPULSE · LOCAL PROBE</b><h1>Network health report</h1>
    <p>24 hours ending {date(data["generated"])}</p>
    <h2>{score(data)} health · {data["open"]} active alerts · {data["scored"]} of {len(sites)} sites scored</h2>
    <table><thead><tr><th>Site</th><th>Latest state</th><th>Health</th><th>Clean / known</th><th>Unknown</th><th>Incidents</th></tr></thead>{table}</table>
    <p>Each site needs three known checks. A clean check returns HTTP 2xx or 3xx without a detected anomaly. A 4xx may reflect access policy or a rejected HEAD request. Each eligible site carries equal weight. Unknown results and gaps are excluded. This score describes sampled checks only.</p>
    <h2>Incident timeline</h2>
    {"<table><thead><tr><th>Site</th><th>Condition</th><th>First confirmed</th><th>State</th><th>Transition</th></tr></thead>" + events + "</table>" if events else "<p>No confirmed incidents in the measured period.</p>"}
    <h2>Incident investigations</h2>
    {"<table><thead><tr><th>Site</th><th>Time</th><th>Assessment</th><th>Evidence</th><th>Next step</th></tr></thead>" + guidance + "</table>" if guidance else "<p>No investigation evidence in this window.</p>"}
    <h2>Repeated alerts · 7 days</h2>
    {"<table><thead><tr><th>Site</th><th>Condition</th><th>Confirmations</th><th>Last seen</th></tr></thead>" + repeats + "</table>" if repeats else "<p>No repeated confirmations recorded.</p>"}
    <p>Separate confirmations can follow a monitoring gap. They do not establish independent outages.</p>
    <p>Coverage ended means monitoring stopped or measurements lapsed. Review the affected site and compare another destination before escalating. This local report includes monitored hostnames.</p></html>"""
