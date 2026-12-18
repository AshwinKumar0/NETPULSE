import json
import sqlite3
import time
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from .analysis import assessments, summarize
from .certificates import WARNING_DAYS, alerts
from .intelligence import additional_findings, comparison
from .local_check import report_local
from .path_report import build as network_report
from .reference import REDIRECTS, comparison_rows, follow_finding, limitation

SCHEMA = Path(__file__).resolve().parents[1] / "design" / "001.sql"
OPTIONS = {
    "dns_timeout_s": 5,
    "https_timeout_s": 8,
    "certificate_warning_days": WARNING_DAYS,
    "ping_timeout_ms": 1200,
    "ping_count": 3,
    "total_timeout_s": 20,
    "interface": "automatic",
}


MODES = {
    "quick": OPTIONS,
    "standard": dict(OPTIONS, ping_count=8, total_timeout_s=35, resolvers=1),
    "deep": dict(
        OPTIONS,
        ping_count=20,
        total_timeout_s=75,
        resolvers=2,
        hop_limit=20,
        hop_wait_ms=400,
        trace_timeout_s=38,
    ),
}


def now():
    return time.time_ns() // 1_000_000


def uid():
    return str(uuid4())


@contextmanager
def open_database(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0 and not db.execute("SELECT 1 FROM sqlite_master").fetchone():
            db.executescript(SCHEMA.read_text(encoding="utf-8-sig"))
        elif version != 1:
            raise RuntimeError("Unknown database version. No changes made.")
        if (
            db.execute("PRAGMA quick_check").fetchone()[0] != "ok"
            or db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise RuntimeError("Database integrity check failed.")
        with db:
            db.execute(
                """UPDATE run SET state='partial',ended_ms=max(?,started_ms),
                          end_reason='Interrupted before completion' WHERE state='running'""",
                (now(),),
            )
            if not db.execute("SELECT id FROM probe").fetchone():
                db.execute(
                    "INSERT INTO probe VALUES (?, 'Local probe', 'portable')", (uid(),)
                )
            db.execute(
                """INSERT OR IGNORE INTO profile_revision VALUES
                ('quick-v1','default',1,?,?)""",
                (now(), json.dumps(OPTIONS)),
            )
            for mode in ("standard", "deep"):
                db.execute(
                    "INSERT OR IGNORE INTO profile_revision VALUES(?,?,1,?,?)",
                    (mode + "-v1", mode, now(), json.dumps(MODES[mode])),
                )
        yield Store(db)


class Store:
    def __init__(self, db):
        self.db = db
        self.folder = (
            Path(db.execute("PRAGMA database_list").fetchone()[2]).resolve().parent
            / "atlas"
        )
        self.probe = db.execute("SELECT id FROM probe LIMIT 1").fetchone()[0]

    def create(self, hostname, context):
        mode = context.get("mode", "quick")
        key = uid()
        with self.db:
            self.db.execute(
                """INSERT INTO run VALUES (?,?,?,?,NULL,?,
                ?,'manual','running','analysis-4',?,NULL)""",
                (
                    key,
                    self.probe,
                    mode + "-v1",
                    now(),
                    str(datetime.now().astimezone().tzinfo),
                    mode,
                    json.dumps(
                        dict(context, probe="Local probe", settings=MODES[mode])
                    ),
                ),
            )
            self.db.execute(
                "INSERT INTO run_target VALUES (?,?,?,?)",
                (uid(), key, hostname, json.dumps({"path": "/", "method": "HEAD"})),
            )
        return key

    def append(
        self,
        key,
        method,
        outcome,
        *,
        family=None,
        ip=None,
        duration=None,
        adapter=None,
        **detail,
    ):
        with self.db:
            cur = self.db.execute(
                """INSERT INTO observation
              SELECT ?,run_id,id,(SELECT count(*) FROM observation WHERE run_id=?),
                     ?,?,?,?,?,?,?,? FROM run_target
              WHERE run_id=? AND EXISTS(SELECT 1 FROM run WHERE id=? AND state='running')""",
                (
                    uid(),
                    key,
                    now(),
                    method,
                    family,
                    ip,
                    adapter,
                    outcome,
                    duration,
                    json.dumps(dict(detail, version=1)),
                    key,
                    key,
                ),
            )
            if cur.rowcount != 1:
                raise ValueError("Observation outside active run")

    def get(self, key):
        row = self.db.execute(
            """SELECT r.*,t.hostname,t.snapshot,t.id target_id
            FROM run r JOIN run_target t ON r.id=t.run_id WHERE r.id=?""",
            (key,),
        ).fetchone()
        if row is None:
            return None
        data = dict(row)
        data["context"] = json.loads(data["context"])
        data["snapshot"] = json.loads(data["snapshot"])
        for table, order in [
            ("observation", "seq"),
            ("finding", "rowid"),
            ("finding_evidence", "rowid"),
        ]:
            data[table] = [
                dict(r)
                for r in self.db.execute(
                    f"SELECT * FROM {table} WHERE run_id=? ORDER BY {order}", (key,)
                )
            ]
        for obs in data["observation"]:
            obs["detail"] = json.loads(obs["detail"])
        if data["rules_version"] in ("analysis-2", "analysis-3", "analysis-4"):
            pings = [r for r in data["observation"] if r["method"] == "icmp"]
            data["icmp_summary"] = [
                dict(ip=ip, **summarize([p for p in pings if p["remote_ip"] == ip]))
                for ip in sorted({p["remote_ip"] for p in pings if p["remote_ip"]})
            ]
        if data["context"].get("local"):
            data["local"] = data["context"].pop("local")
        if data["context"].get("reference"):
            data["reference_comparison"] = comparison_rows(data)
            # Translate the ambiguous v0.3 message when displaying older evidence.
            # Keep the stored record intact and retain original wording in exports.
            for f in data["finding"]:
                if (
                    f["scope"] != "Reference"
                    or f["explanation"]
                    != "No independent comparison on a matching adapter."
                ):
                    continue
                ids = {
                    link["observation_id"]
                    for link in data["finding_evidence"]
                    if link["finding_id"] == f["id"]
                }
                pair = {o["method"]: o for o in data["observation"] if o["id"] in ids}
                target = pair.get("https_retry") or pair.get("https")
                ref = pair.get("reference_https")
                if target and ref and (issue := limitation(target, ref)):
                    f["original_explanation"] = f["explanation"]
                    f["original_next_step"] = f["next_step"]
                    f["explanation"], f["next_step"] = issue
        if data["state"] != "running":
            data["network"] = data["context"].pop("network", None)
            if data["network"] is None:
                data["network"] = network_report(self.db, data, self.folder)
                data["network"]["reconstructed"] = True
        return dict(data, schema_version=1)

    def recent(self, before=None):
        bound = (2**63 - 1, "")
        if before:
            cursor = self.db.execute(
                "SELECT started_ms,id FROM run WHERE id=?", (before,)
            ).fetchone()
            if cursor is None:
                raise KeyError(before)
            bound = tuple(cursor)
        rows = [
            dict(row)
            for row in self.db.execute(
                """SELECT r.id,t.hostname,r.started_ms,r.state,r.mode,
             json_extract(r.context,'$.reference') AS reference
             FROM run r JOIN run_target t ON t.run_id=r.id WHERE (r.started_ms,r.id)<(?,?)
             ORDER BY r.started_ms DESC,r.id DESC LIMIT 31""",
                bound,
            )
        ]
        return {
            "items": rows[:30],
            "next_cursor": rows[29]["id"] if len(rows) > 30 else None,
        }

    def finish(self, key, state, reason=None, verification=None):
        run = self.get(key)
        rows = run["observation"]
        if local := report_local(run):
            run["context"]["local"] = local
        run["context"]["network"] = network_report(
            self.db, run, self.folder, verification
        )
        if state == "complete":
            run["context"]["comparisons"] = [
                comparison(self.db, run, r) for r in rows if r["method"] == "https"
            ]
        with self.db:
            for obs in run["observation"]:
                if obs["method"] not in ("https", "https_retry"):
                    continue
                verdict, text, action = interpret(obs)
                fid = uid()
                self.db.execute(
                    """INSERT INTO finding VALUES (?,?,?,'HTTPS access',?,NULL,?,?)""",
                    (fid, key, run["target_id"], verdict, text, action),
                )
                self.db.execute(
                    "INSERT INTO finding_evidence VALUES (?,?,?,'supports')",
                    (key, fid, obs["id"]),
                )
            for scope, confidence, verdict, text, action, refs in [
                *assessments(rows),
                *alerts(self.db, run),
                *additional_findings(rows),
            ]:
                fid = uid()
                self.db.execute(
                    "INSERT INTO finding VALUES (?,?,?,?,?,?,?,?)",
                    (
                        fid,
                        key,
                        run["target_id"],
                        scope,
                        verdict,
                        confidence,
                        text,
                        action,
                    ),
                )
                self.db.executemany(
                    "INSERT INTO finding_evidence VALUES (?,?,?,'supports')",
                    [(key, fid, ref["id"]) for ref in refs],
                )
            self.db.execute(
                "UPDATE run SET state=?,ended_ms=max(?,started_ms),end_reason=?,context=? WHERE id=?",
                (state, now(), reason, json.dumps(run["context"]), key),
            )


def interpret(obs):
    outcome = obs.get("outcome")
    if outcome in ("skipped", "unavailable", "cancelled"):
        return (
            "inconclusive",
            f"HTTPS check {outcome}.",
            "Review the recorded reason. No service failure can be inferred.",
        )
    if outcome in ("timeout", "error") and obs["detail"].get("status"):
        return (
            "inconclusive",
            f"HTTP {obs['detail']['status']} was recorded before the request ended with an error.",
            "Check request evidence before treating the response as complete.",
        )
    if obs["detail"].get("tls_verified") is False:
        return (
            "inconclusive",
            "HTTPS verification did not complete.",
            "Review TLS evidence and keep certificate verification enabled.",
        )
    if obs["detail"].get("follow_up"):
        return follow_finding(obs)
    status = obs["detail"].get("status")
    if not status:
        return (
            "inconclusive",
            "No HTTP response confirmed.",
            "Check the phase error and compare another connection.",
        )
    if 200 <= status < 300:
        return (
            "good",
            f"HTTPS HEAD returned {status}.",
            "This confirms the tested request only.",
        )
    if status in REDIRECTS:
        return (
            "unrated",
            f"HTTP {status} redirect received.",
            "The destination of the redirect was not tested.",
        )
    return (
        "unrated",
        f"HTTP {status} received. The responder was reachable.",
        "Check the service or upstream responder."
        if status >= 500
        else "Check the requested resource and access policy.",
    )
