"""Local monitoring. Never repeat a full diagnostic or speed test."""

import asyncio
import ipaddress
import json
import sqlite3
import time
from pathlib import Path
from statistics import median

from . import investigation, noc, probes, supportlog
from .database import now

MINUTE = 60_000
WEEK = 7 * 24 * 60 * MINUTE
ACTIONS = {
    "DNS lookup failed": "Check the hostname and try another site before changing DNS.",
    "Certificate check failed": "Check the PC clock and certificate report with IT.",
    "HTTPS connection failed": "Try another site and run Deep to compare routes.",
    "Server error": "Review the HTTP status with the website operator.",
    "Slow HTTPS": "Compare the route and timing with a Deep check.",
    "Slow DNS": "Compare DNS resolvers in a Standard check.",
    "Slow ping": "Check Wi-Fi and compare the gateway in a manual check.",
    "Missing ping replies": "Check for filtering. HTTPS still responded.",
}


async def check(host):
    point = {}

    def dns(method, outcome, **d):
        if d.get("duration") is not None:
            point["dns"] = round(d["duration"] / 1000, 2)

    addresses = await probes.lookup(host, dns, "dns")
    if not addresses:
        return {**point, "failure": "DNS lookup failed"}
    ip = next(
        (
            ip
            for ip in addresses
            if not (
                ipaddress.ip_address(ip).is_multicast
                or ipaddress.ip_address(ip).is_unspecified
                or ipaddress.ip_address(ip).is_link_local
            )
        ),
        None,
    )
    if not ip:
        return {**point, "unknown": True}
    point["ip"] = ip
    try:
        from .advanced import networks
        from .local_check import best, win

        route = best(ip, win.adapters()) or {}
        point.update(
            source=route.get("source"),
            gateway=route.get("gateway"),
            interface=route.get("adapter"),
            asn=networks([ip])[1].get(ip, {}).get("asn"),
        )
    except (OSError, AttributeError, ValueError):
        pass
    replies = []

    def echo(method, outcome, **d):
        if outcome == "observed":
            replies.append(d.get("duration"))
        elif d.get("reason") == "no_reply":
            point["missed"] = point.get("missed", 0) + 1

    async with asyncio.TaskGroup() as group:
        group.create_task(probes.ping(ip, echo, 3))
        web = group.create_task(
            probes._web_request(
                host, ip, probes.context()["adapters"], f"https://{host}/", "HEAD", 5
            )
        )
    outcome, d, location = web.result()
    # Monitoring uses the same bounded follow-up as a manual check: a HEAD
    # 301/302 is followed and a refused HEAD (405) retried with GET, within
    # a short budget so the 12-second cycle bound still holds. The stored
    # status/timings describe the final request; the first response remains
    # the HEAD result in the follow-up record.
    final = d
    no_final = False
    if (
        outcome == "observed"
        and d.get("tls_verified")
        and d.get("status") in (301, 302, 405)
    ):
        follow = {"steps": [], "final_status": None}
        try:
            async with asyncio.timeout(4):
                follow["stop_reason"] = await probes._follow(
                    host,
                    ip,
                    probes.context()["adapters"],
                    f"https://{host}/",
                    d,
                    location,
                    follow,
                )
        except TimeoutError:
            follow["stop_reason"] = "request_timeout"
        # A redirect/405 whose follow-up never produced a final response is
        # unknown evidence, not a clean 3xx sample.
        no_final = not follow.get("final_status")
        if follow["steps"]:
            final = follow["steps"][-1]
            outcome = final.get("outcome", outcome)
    timed = [v for v in replies if v is not None]
    if timed:
        point["ping"] = round(median(timed) / 1000, 2)
    if len(replies) + point.get("missed", 0) == 3:
        point["loss"] = round(100 * (3 - len(replies)) / 3, 1)
    status = final.get("status") or d.get("status")
    point.update(status=status, adapter=final.get("adapter") or d.get("adapter"))
    if point["adapter"] and point.get("interface") != point["adapter"]:
        point.update(gateway=None, source=None)
    for field, key in [
        ("tcp", "tcp_ready_us"),
        ("tls", "tls_us"),
        ("first", "ttfb_us"),
    ]:
        if final.get(key) is not None:
            point[field] = final[key] / 1000
    reason = final.get("reason") or d.get("reason")
    if status and 200 <= status < 300:
        reason = None
    point["reason"] = reason
    if no_final:
        point["unknown"] = True
    elif reason == "certificate_validation":
        point["failure"] = "Certificate check failed"
    elif outcome == "observed" and status:
        point["web"] = round((final.get("duration") or 0) / 1000, 2) or None
        if status >= 500:
            point["failure"] = "Server error"
    elif reason in (
        "connection_failed",
        "tls_negotiation",
        "request_timeout",
        "command_timeout",
    ):
        point["failure"] = "HTTPS connection failed"
    else:
        point["unknown"] = True
    return point


def classify(p, history):
    if p.get("unknown"):
        return None
    if p.get("failure"):
        return p["failure"]
    if not p.get("adapter"):
        # Timing baselines are scoped by adapter. Without a measured adapter
        # no timing anomaly can be confirmed and the reading must not count
        # as clean timing evidence (see timing_unknown in noc.summarize).
        # Returning "" still lets a responding sample confirm recovery of a
        # failure-category incident (e.g. DNS lookup), whose recovery is
        # response-based rather than baseline-based; decide() blocks timing
        # recovery here via learned == 0.
        p["learned"] = 0
        p["timing_unknown"] = True
        return ""
    prior = [
        q
        for q in history
        if not q.get("issue")
        and not q.get("unknown")
        and q.get("adapter") == p["adapter"]
        and q.get("ip") == p["ip"]
        and q.get("status") == p.get("status")
    ][:30]
    p["learned"] = len(prior)
    for key, label, floor in [
        ("dns", "Slow DNS", 50),
        ("web", "Slow HTTPS", 150),
        ("ping", "Slow ping", 30),
    ]:
        values = [q[key] for q in prior if q.get(key) is not None]
        if len(values) < 8 or p.get(key) is None:
            continue
        center = median(values)
        if key == "web":
            p["baseline"] = center
        mad = median(abs(v - center) for v in values)
        if p[key] > center + max(floor, center, 6 * mad):
            p["evidence"] = f"{p[key]:g} ms vs typical {center:g} ms"
            return label
    if (p.get("loss") or 0) >= 66 and sum(q.get("loss") == 0 for q in prior) >= 8:
        return "Missing ping replies"
    return ""


TIMING = {
    "Slow DNS": "dns",
    "Slow HTTPS": "web",
    "Slow ping": "ping",
    "Missing ping replies": "loss",
}


def decide(p, history):
    issue = classify(p, history)
    p["issue"] = issue
    prev = (
        history[0] if history and 0 < p["ts"] - history[0]["ts"] <= 3 * MINUTE else {}
    )
    active = prev.get("active")
    scope = [p.get(k) for k in ("adapter", "ip", "status")]
    if active in TIMING:
        if p.get("adapter") and prev.get("scope") != scope:
            active = None
        else:
            p["scope"] = prev.get("scope")
    p["active"] = active
    if issue is None or issue != prev.get("issue") or (issue or None) == active:
        return
    if issue in TIMING:
        if scope != [prev.get(k) for k in ("adapter", "ip", "status")]:
            return
        p["scope"] = scope
    if not issue and active in TIMING:
        field = TIMING[active]
        if any(r.get(field) is None or r.get("learned", 0) < 8 for r in [p, prev]):
            return
    p["active"] = issue or None
    p["event"] = issue or f"Recovered · {active}"


_SCHEMA = """
CREATE TABLE IF NOT EXISTS config(host TEXT,paused INTEGER);
INSERT INTO config SELECT 'example.com',0 WHERE NOT EXISTS(SELECT 1 FROM config);
CREATE TABLE IF NOT EXISTS fleet(host TEXT PRIMARY KEY, kind TEXT);
CREATE TABLE IF NOT EXISTS preferences(notify INTEGER);
INSERT INTO fleet SELECT 'example.org','reference' WHERE NOT EXISTS(SELECT 1 FROM preferences) AND EXISTS(SELECT 1 FROM config WHERE host='example.com');
INSERT INTO preferences(notify) SELECT 1 WHERE NOT EXISTS(SELECT 1 FROM preferences);
CREATE TABLE IF NOT EXISTS samples(host TEXT,ts INTEGER,data TEXT,PRIMARY KEY(host,ts));
CREATE INDEX IF NOT EXISTS age ON samples(ts);
"""


def _loads(data):
    """Monitoring samples are a disposable cache: skip unreadable rows."""
    try:
        value = json.loads(data)
    except (ValueError, TypeError):
        return None
    return value if isinstance(value, dict) else None


def _monitor_connect(path):
    """Open the monitoring store, quarantining a damaged file by rename.

    Monitoring samples are a seven-day cache, unlike history: a damaged
    monitoring database must never brick the application. The damaged file
    is preserved beside the original (never deleted) and a fresh store is
    created; the caller surfaces `recovered` in the monitor view.
    """
    db = sqlite3.connect(path, timeout=5)
    try:
        db.execute("PRAGMA busy_timeout=5000")
        db.executescript(_SCHEMA)
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise sqlite3.DatabaseError("quick_check failed")
        return db, False
    except sqlite3.DatabaseError:
        db.close()
        if str(path) == ":memory:":
            raise
        target = Path(path)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        quarantined = target.with_name(f"{target.name}.corrupt-{stamp}")
        counter = 2
        while quarantined.exists():
            quarantined = target.with_name(f"{target.name}.corrupt-{stamp}-{counter}")
            counter += 1
        target.replace(quarantined)
        for suffix in ("-wal", "-shm"):
            sidecar = target.with_name(target.name + suffix)
            if sidecar.exists():
                sidecar.replace(
                    target.with_name(quarantined.name + suffix)
                )
        db = sqlite3.connect(path, timeout=5)
        db.execute("PRAGMA busy_timeout=5000")
        db.executescript(_SCHEMA)
        return db, True


class Watch:
    def __init__(self, path, enabled=True, notify=None):
        self.output = (
            Path(path).with_name("NetPulse-management.html")
            if str(path) != ":memory:"
            else None
        )
        self.report_error = False
        self.db, self.recovered = _monitor_connect(path)
        with self.db:
            self.db.execute("DELETE FROM samples WHERE ts<?", (now() - WEEK,))
        config = self.db.execute("SELECT host,paused FROM config").fetchone()
        if config is None:
            with self.db:
                self.db.execute(
                    "INSERT INTO config VALUES ('example.com',0)"
                )
            config = ("example.com", 0)
        self.host, paused = config
        try:
            self.host = probes.host_name(self.host) if self.host else None
        except ValueError:
            self.host = None
        if "site_limit" not in {
            c[1] for c in self.db.execute("PRAGMA table_info(preferences)")
        }:
            with self.db:
                self.db.execute(
                    "ALTER TABLE preferences ADD COLUMN site_limit INTEGER NOT NULL DEFAULT 6"
                )
        pref = self.db.execute(
            "SELECT notify,site_limit FROM preferences"
        ).fetchone()
        if pref is None:
            with self.db:
                self.db.execute("INSERT INTO preferences VALUES (1,6)")
            pref = (1, 6)
        self.paused = bool(paused)
        self.enabled = enabled
        self.notify = notify
        self.site_limit = pref[1] if pref[1] and 2 <= pref[1] <= 32 else 6
        if self.site_limit != pref[1]:
            with self.db:
                self.db.execute(
                    "UPDATE preferences SET site_limit=?", (self.site_limit,)
                )
        self.notifications = bool(pref[0])
        self.notify_error = False
        self.snapshot = None
        self.job = None
        self.busy = False
        self.error = False
        self.wake = asyncio.Event()

    def targets(self):
        return list(
            dict.fromkeys(
                [
                    *([self.host] if self.host else []),
                    *[
                        probes.host_name(r[0])
                        for r in self.db.execute(
                            "SELECT host FROM fleet ORDER BY kind DESC,host"
                        )
                    ],
                ]
            )
        )

    def configure(self, action, value):
        if action == "notify":
            self.notifications = value == "on"
            with self.db:
                self.db.execute(
                    "UPDATE preferences SET notify=?", (self.notifications,)
                )
            self.notify_error = False
            return
        sites = self.targets()
        if action == "limit":
            limit = (
                int(value)
                if value.isascii() and value.isdigit() and len(value) <= 2
                else 0
            )
            if not 2 <= limit <= 32:
                raise ValueError("Choose a limit from 2 to 32 sites.")
            if limit < len(sites):
                raise ValueError("Remove sites before reducing the limit.")
            with self.db:
                self.db.execute("UPDATE preferences SET site_limit=?", (limit,))
            self.site_limit = limit
            return

        host = probes.host_name(value)
        primary = self.host
        with self.db:
            if action == "add":
                if host in sites:
                    raise ValueError("This site is already monitored.")
                if len(sites) >= self.site_limit:
                    raise ValueError(
                        "Site limit reached. Raise the limit or remove a site."
                    )
                if primary:
                    self.db.execute("INSERT INTO fleet VALUES (?, 'pin')", (host,))
                else:
                    primary = host
            elif action in ("remove", "promote"):
                if host not in sites:
                    raise ValueError("This site is no longer monitored.")
                if action == "promote":
                    if primary == host:
                        return
                    kind = self.db.execute(
                        "SELECT kind FROM fleet WHERE host=?", (host,)
                    ).fetchone()[0]
                    self.db.execute(
                        "INSERT OR REPLACE INTO fleet VALUES (?,?)", (primary, kind)
                    )
                    primary = host
                elif host == primary:
                    primary = sites[1] if len(sites) > 1 else None
                self.db.execute("DELETE FROM fleet WHERE host=?", (host,))
            else:
                raise ValueError("Unknown monitoring action.")
            if primary != self.host:
                self.db.execute("DELETE FROM fleet WHERE host=?", (primary,))
                self.db.execute("UPDATE config SET host=?", (primary,))
        self.host = primary
        self.change()

    def overview(self):
        stamp = now()
        if not self.snapshot or abs(stamp - self.snapshot["generated"]) > 15000:
            self.snapshot = noc.dashboard(self.db, self.targets(), stamp, self.paused)
        return self.snapshot

    def change(self, host=None, paused=None, busy=None, reference=None):
        self.snapshot = None
        with self.db:
            if host is not None:
                self.db.execute("DELETE FROM fleet WHERE kind='reference'")
                if reference and reference != host:
                    self.db.execute(
                        "INSERT OR IGNORE INTO fleet VALUES (?, 'reference')",
                        (reference,),
                    )
                distinct = {
                    host,
                    *(row[0] for row in self.db.execute("SELECT host FROM fleet")),
                }
                if len(distinct) > self.site_limit:
                    raise ValueError(
                        "Raise the site limit in Targets or run a one-time check."
                    )
                self.db.execute("UPDATE config SET host=?", (host,))
            if paused is not None:
                self.db.execute("UPDATE config SET paused=?", (paused,))
        if host is not None:
            self.host = host
        if paused is not None:
            self.paused = paused
        if busy is not None:
            self.busy = busy
        if self.job and not self.job.done():
            self.job.cancel()
        self.wake.set()

    def record(self, p, host=None):
        host = host or self.host
        self.snapshot = None
        stamp = now()
        p["ts"] = stamp
        history = [
            row
            for row in (
                _loads(r[0])
                for r in self.db.execute(
                    "SELECT data FROM samples WHERE host=? AND ts BETWEEN ? AND ? ORDER BY ts DESC LIMIT 240",
                    (host, stamp - WEEK, stamp - 1),
                )
            )
            if row is not None and isinstance(row.get("ts"), (int, float))
        ]
        decide(p, history)
        # Persist a single-site explanation even if a manual run preempts the cycle.
        if p.get("event") and p.get("active"):
            p["investigation"] = investigation.explain(host, {host: p})
        with self.db:
            self.db.execute("DELETE FROM samples WHERE ts<?", (stamp - WEEK,))
            self.db.execute(
                "INSERT OR REPLACE INTO samples VALUES (?,?,?)",
                (host, stamp, json.dumps(p)),
            )

        if self.notifications and self.notify and p.get("event"):
            try:
                self.notify(host, p["event"])
                self.notify_error = False
            except Exception as exc:  # noqa: BLE001 - notification failure must never interrupt sampling
                self.notify_error = True
                supportlog.event(
                    "warning", "notification_failed", error=type(exc).__name__
                )

    def view(self, hours, selected=None):
        host = selected if selected in self.targets() else self.host
        stamp = now()
        start = stamp - hours * 60 * MINUTE
        rows = [
            row
            for row in (
                _loads(r[0])
                for r in self.db.execute(
                    "SELECT data FROM samples WHERE host=? AND ts BETWEEN ? AND ? ORDER BY ts",
                    (host, start, stamp),
                )
            )
            if row is not None and isinstance(row.get("ts"), (int, float))
        ]
        last = rows[-1] if rows else {}
        live = (
            last.get("active")
            if last.get("ts", 0) > stamp - 3 * MINUTE and not self.paused
            else None
        )
        events = [r for r in reversed(rows) if r.get("event")][:30]
        # Per-bucket peaks preserve brief spikes in longer views.
        width = max(MINUTE, hours * 60 * MINUTE // 180)
        buckets = {}
        for row in rows:
            slot = row["ts"] // width
            b = buckets.setdefault(slot, {"ts": row["ts"]})
            for key in ("ping", "web", "dns", "loss"):
                if row.get(key) is not None:
                    b[key] = max(b.get(key, 0), row[key])
        return {
            "host": host,
            "primary": self.host,
            "site_limit": self.site_limit,
            "reference": next(
                (
                    r[0]
                    for r in self.db.execute(
                        "SELECT host FROM fleet WHERE kind='reference'"
                    )
                ),
                None,
            ),
            "fleet": self.overview(),
            "notifications": self.notifications,
            "notify_error": self.notify_error,
            "monitor_recovered": self.recovered,
            "report_error": self.report_error,
            "paused": self.paused,
            "busy": self.busy,
            "error": self.error,
            "last": last,
            "active": live,
            "action": ACTIONS.get(live),
            "events": events,
            "points": list(buckets.values()),
            "width": width,
            "count": len(rows),
            "now": stamp,
        }

    async def cycle(self):
        async def one(host):
            try:
                return await asyncio.wait_for(check(host), 12)
            except Exception:  # noqa: BLE001 - isolate a failed probe from other targets
                return {"unknown": True}

        targets = self.targets()
        points = {}
        for i in range(0, len(targets), 2):
            pair = targets[i : i + 2]
            results = await asyncio.gather(*(one(host) for host in pair))
            if self.wake.is_set():
                return
            for host, p in zip(pair, results, strict=True):
                self.record(p, host)
                points[host] = p
        try:
            findings = await investigation.investigate(points)
        except Exception as exc:  # noqa: BLE001 - extra diagnostics must never stop future checks
            supportlog.event(
                "warning", "investigation_failed", error=type(exc).__name__
            )
            findings = {
                h: investigation.explain(h, points)
                for h, p in points.items()
                if p.get("event") and p.get("active")
            }
        if findings and not self.wake.is_set():
            with self.db:
                for host, finding in findings.items():
                    p = points[host]
                    p["investigation"] = finding
                    self.db.execute(
                        "UPDATE samples SET data=? WHERE host=? AND ts=?",
                        (json.dumps(p), host, p["ts"]),
                    )
            self.snapshot = None

    async def run(self):
        while True:
            self.wake.clear()
            if self.paused or self.busy or not self.enabled or not self.host:
                await self.wake.wait()
                continue
            start = time.monotonic()
            try:
                self.job = asyncio.create_task(self.cycle())
                try:
                    await self.job
                    if self.output and not self.wake.is_set():
                        try:
                            temp = self.output.with_suffix(".tmp")
                            temp.write_text(
                                noc.management(self.overview()), encoding="utf8"
                            )
                            temp.replace(self.output)
                            self.report_error = False
                        except OSError:
                            self.report_error = True
                except asyncio.CancelledError:
                    if asyncio.current_task().cancelling():
                        raise
                    continue
                self.error = False
            except sqlite3.Error as exc:
                self.error = True
                supportlog.event(
                    "error", "monitor_storage_error", error=type(exc).__name__
                )
            finally:
                self.job = None
            try:
                await asyncio.wait_for(
                    self.wake.wait(), max(1, 60 - (time.monotonic() - start))
                )
            except TimeoutError:
                pass
