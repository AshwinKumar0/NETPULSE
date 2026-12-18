"""Build the read-only lookup snapshot from IPtoASN's combined gzip TSV."""

import gzip
import socket
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

root = Path(__file__).resolve().parents[1]
output = root / "resources/asn.sqlite"
if output.exists():
    raise SystemExit(
        "Keep existing snapshot. Build a replacement in a fresh directory."
    )
output.parent.mkdir(exist_ok=True)
db = sqlite3.connect(output)
db.executescript("""
CREATE TABLE ranges(family INTEGER, lo BLOB, hi BLOB, asn INTEGER, PRIMARY KEY(family,lo)) WITHOUT ROWID;
CREATE TABLE owners(asn INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE metadata(imported TEXT);
""")
with (
    db,
    gzip.open(root / "build/asn.gz", "rt", encoding="utf-8", errors="replace") as src,
):
    owners = {}
    for line in src:
        lo, hi, n, _, name = line.rstrip("\n").split("\t", 4)
        if n == "0":
            continue
        family = socket.AF_INET6 if ":" in lo else socket.AF_INET
        db.execute(
            "INSERT INTO ranges VALUES(?,?,?,?)",
            (
                6 if ":" in lo else 4,
                socket.inet_pton(family, lo),
                socket.inet_pton(family, hi),
                int(n),
            ),
        )
        owners[int(n)] = name
    db.executemany("INSERT INTO owners VALUES(?,?)", owners.items())
    db.execute(
        "INSERT INTO metadata VALUES(?)", (datetime.now(UTC).date().isoformat(),)
    )
print(db.execute("SELECT family,count(*) FROM ranges GROUP BY family").fetchall())
db.close()
