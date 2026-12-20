"""Build from the verified, data-free portable ZIP. Run from the repository root."""

import hashlib
import os
import subprocess
import zipfile
from pathlib import Path

root = Path("dist/release-155")
app = root / "NetPulse"
archive = Path("dist/release-155/NetPulse-1.5.5-Windows.zip")
with zipfile.ZipFile(archive) as z:
    assert not any(p.lower().startswith("netpulse/data/") for p in z.namelist())
    assert (
        z.read("NetPulse/_internal/netpulse/ui.html")
        == Path("netpulse/ui.html").read_bytes()
    )
    assert not app.exists(), "Use a fresh staging folder"
    z.extractall(root)
for file, source in [
    ("LICENSE", "LICENSE"),
    ("Third party notices.txt", "docs/THIRD-PARTY.txt"),
    ("Quick start.txt", "QUICKSTART.md"),
]:
    if (app / file).read_bytes() != Path(source).read_bytes():
        raise SystemExit(f"Stale distribution file: {file}")
files = list(app.rglob("*"))
with Path("build/setup-remove.nsh").open("w", encoding="utf-8-sig") as f:
    for p in sorted(files, key=lambda p: len(p.parts), reverse=True):
        cmd = "RMDir" if p.is_dir() else "Delete"
        print(cmd, '"$INSTDIR\\' + str(p.relative_to(app)) + '"', file=f)
compiler = os.environ.get("NSIS", "build/setup-tools/makensis.exe")
signed = bool(os.environ.get("NETPULSE_CERT"))
flags = ["/DSIGN"] if signed else []
subprocess.run([compiler, "/V2", *flags, "setup.nsi"], check=True)
exe = root / "NetPulse-Setup-1.5.5.exe"
if signed:
    subprocess.run(["pwsh", "-NoProfile", "-File", "tools/sign.ps1", exe], check=True)
(root / "SHA256SUMS.txt").write_text(
    "".join(
        f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n"
        for f in (exe, archive)
    ),
    encoding="utf8",
)
