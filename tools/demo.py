"""Create offline examples for prototype/workflow.cjs without reading operator data."""

import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from netpulse import watch
from netpulse.database import open_database

out = root / "design/shift-workflow"
out.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as temp:
    w = watch.Watch(Path(temp) / "monitoring.sqlite", False)
    for domain in ["portal.example.test", "api.example.test"]:
        w.configure("add", domain)
    now = watch.now()
    for i in range(35):
        with patch.object(watch, "now", return_value=now - (34 - i) * 60000):
            for j, host in enumerate(w.targets()):
                slow = host == "portal.example.test" and i >= 32
                w.record(
                    {
                        "ip": "192.0.2." + str(j + 1),
                        "adapter": "Ethernet",
                        "status": 503 if slow else 200,
                        "web": 850 if slow else 74 + i % 5 + j * 8,
                        "dns": 12,
                        "ping": 23 + j,
                        "loss": 0,
                    },
                    host,
                )
    with open_database(Path(temp) / "history.sqlite") as db:
        runs = {}
        for i in range(20):
            key = db.create(
                "portal.example.test" if i == 19 else f"site{i}.example.test",
                {"mode": "quick"},
            )
            db.append(key, "dns", "observed", answers=["192.0.2.1"], duration=3200)
            db.append(
                key,
                "icmp",
                "timeout",
                family=4,
                ip="192.0.2.1",
                attempt=1,
                reason="no_reply",
            )
            db.append(
                key,
                "https",
                "observed",
                family=4,
                ip="192.0.2.1",
                status=503,
                request="HEAD /",
                tls_verified=True,
                proxy="direct",
                ttfb_us=845070,
            )
            db.append(
                key,
                "https",
                "observed",
                family=6,
                ip="2001:db8::1",
                status=200,
                request="HEAD /",
                tls_verified=True,
                proxy="direct",
                ttfb_us=97500,
            )
            db.finish(key, "complete")
            runs[key] = db.get(key)
        data = {
            "runs": runs,
            "history": db.recent(),
            "monitor": w.view(1),
            "capabilities": runs[key]["context"],
        }
        (out / "data.json").write_text(json.dumps(data), encoding="utf8")
    w.db.close()
