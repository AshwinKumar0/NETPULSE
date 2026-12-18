"""Render the workspace matrix against temporary copies of a portable data folder."""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from netpulse.database import Store
from netpulse.watch import Watch

src = Path(sys.argv[1])
with tempfile.TemporaryDirectory() as folder:
    tmp = Path(folder)

    def backup(name):
        old = sqlite3.connect((src / name).resolve().as_uri() + "?mode=ro", uri=True)
        db = sqlite3.connect(tmp / name)
        old.backup(db)
        old.close()
        db.row_factory = sqlite3.Row
        return db

    db = backup("history.sqlite")
    backup("monitoring.sqlite").close()
    w = Watch(tmp / "monitoring.sqlite", False)
    s = Store(db)
    ls = s.recent()
    if "--shift" in sys.argv or "--fixture" in sys.argv:
        while ls["next_cursor"]:
            page = s.recent(ls["next_cursor"])
            ls["items"].extend(page["items"])
            ls["next_cursor"] = page["next_cursor"]
    runs = {k["id"]: s.get(k["id"]) for k in ls["items"]}
    print(len(runs), [x["mode"] for x in ls["items"]][:12])
    ls["items"].sort(
        key=lambda x: -(10 * (x["mode"] == "deep") + int(bool(x.get("reference"))))
    )
    first = runs[ls["items"][0]["id"]]

    (tmp / "data.json").write_text(
        json.dumps(
            {
                "runs": runs,
                "history": ls,
                "monitor": w.view(1),
                "capabilities": first["context"],
            }
        ),
        encoding="utf8",
    )
    w.db.close()
    db.close()
    if "--fixture" in sys.argv:
        (root / "design/shift-workflow/data.json").write_bytes(
            (tmp / "data.json").read_bytes()
        )
        sys.exit(0)
    subprocess.run(
        (
            ["node", "shift.cjs", "recheck"]
            if "--shift" in sys.argv
            else ["node", "check-atlas.cjs"]
        ),
        cwd=root / "prototype",
        env={**os.environ, "NETPULSE_TEST_FOLDER": folder},
        check=True,
    )
