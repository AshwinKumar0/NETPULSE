"""Exercise the actual installer only on a disposable Windows hosted runner."""
import hashlib
import os
import shutil
import subprocess
import time
from pathlib import Path

if os.getenv("RUNNER_ENVIRONMENT") != "github-hosted":
    raise SystemExit("Requires a disposable GitHub-hosted runner")

root = Path("dist/release-155")
for line in (root / "SHA256SUMS.txt").read_text().splitlines():
    digest, name = line.split("  ")
    assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest

target = Path(os.environ["LOCALAPPDATA"]) / "Programs/NetPulse"
link = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/NetPulse.lnk"
assert not target.exists() and not link.exists()
exe = target / "NetPulse.exe"
history = target / "data/marker.txt"
for upgrade in (False, True):
    if upgrade:
        shutil.copytree("dist/release-154/NetPulse", target, dirs_exist_ok=True)
    subprocess.run([root / "NetPulse-Setup-1.5.5.exe", "/S"], check=True, timeout=120)
    assert link.exists() and exe.read_bytes() == (root / "NetPulse/NetPulse.exe").read_bytes()
    if not upgrade:
        assert not history.parent.exists()
        history.parent.mkdir()
        history.write_text("synthetic")
    assert history.read_text() == "synthetic"
    subprocess.run([exe, "--self-test"], check=True, timeout=90)
    subprocess.run([target / "Uninstall.exe", "/S"], check=True, timeout=60)
    for _ in range(150):
        if not link.exists() and not exe.exists() and not (target / "Uninstall.exe").exists():
            break
        time.sleep(0.2)
    assert not link.exists() and not exe.exists() and history.read_text() == "synthetic"
    print("Upgrade" if upgrade else "Clean install", "startup, uninstall and marker passed")
