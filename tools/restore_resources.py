"""Restore only the required databases from the pinned release."""

import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
name = "NetPulse-1.5.2-Windows.zip"
archive = Path(sys.argv[1]) if len(sys.argv) > 1 else root.parent / "Release" / name
expected = next(
    line.split()[0]
    for line in (root / "docs/SHA256SUMS.txt").read_text().splitlines()
    if line.endswith("  " + name)
)


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


if digest(archive) != expected:
    raise SystemExit("Portable archive checksum mismatch")
folder = root / "resources"
folder.mkdir(exist_ok=True)
with ZipFile(archive) as z:
    for file in ("asn.sqlite", "asn.mmdb", "city.mmdb"):
        target = folder / file
        data = z.read("NetPulse/_internal/resources/" + file)
        if target.exists():
            if digest(target) != hashlib.sha256(data).hexdigest():
                raise SystemExit(
                    f"Existing {file} differs. Preserve and review it first."
                )
        else:
            with target.open("xb") as handle:
                handle.write(data)
        print("Verified", file)
