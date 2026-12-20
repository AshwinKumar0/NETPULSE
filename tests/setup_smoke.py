"""Isolated installer checks. Run from repository root after make_setup.py."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import winreg
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netpulse.database import open_database


def sha(path):
    return hashlib.sha256(path.read_bytes()).digest()


with tempfile.TemporaryDirectory(dir=Path("build").resolve()) as temp:
    work = Path(temp)
    target = work / "NetPulse test"
    name = "NetPulseTest" + uuid4().hex
    reg = "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\" + name
    link = (
        Path(os.environ["APPDATA"])
        / "Microsoft/Windows/Start Menu/Programs"
        / (name + ".lnk")
    )
    shutil.copytree("dist/release-154/NetPulse", target)
    history = target / "data/history.sqlite"
    with open_database(history) as db:
        k = db.create("synthetic.test", {"mode": "quick"})
        db.finish(k, "complete")
    before = sha(history)
    exe = target / "NetPulse.exe"
    for missing in [True, False]:
        src = Path("setup.nsi").read_text(encoding="utf-8-sig")
        src = (
            src.replace('Uninstall\\NetPulse"', "Uninstall\\" + name + '"')
            .replace("NetPulse.lnk", name + ".lnk")
            .replace('Programs\\NetPulse"', "Programs\\" + name + '"')
            .replace("SetCompressor zlib", "SetCompress off")
        )
        out = work / ("missing.exe" if missing else "upgrade.exe")
        src = "\n".join(
            'OutFile "' + str(out) + '"' if l.startswith("OutFile ") else l
            for l in src.splitlines()
        )
        assert (
            name in src
            and "NetPulse.lnk" not in src
            and 'Uninstall\\NetPulse"' not in src
        )
        if missing:
            src = src.replace("F3017226", "00000000")
        script = work / "test.nsi"
        script.write_text(src, encoding="utf-8-sig")
        subprocess.run(
            [os.environ.get("NSIS", "build/setup-tools/makensis.exe"), "/NOCD", "/V2", script], check=True
        )

        def run_setup(out=out):
            return subprocess.run(
                f'"{out}" /S /D={target}', check=False, timeout=60
            ).returncode

        if missing:
            assert run_setup() == 1603
            continue
        with exe.open("rb"):
            assert run_setup() == 32
        assert run_setup() == 0
        try:
            assert link.exists() and sha(history) == before
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg) as key:
                assert winreg.QueryValueEx(key, "DisplayIcon")[0] == str(exe)
            subprocess.run([exe, "--self-test"], check=True, timeout=60)
            assert sha(target / "Third party notices.txt") == sha(
                Path("dist/release-155/NetPulse/Third party notices.txt")
            )
        finally:
            subprocess.run([target / "Uninstall.exe", "/S"], check=True, timeout=60)
            for _ in range(100):
                if not link.exists() and not exe.exists():
                    break
                time.sleep(0.1)
        assert not link.exists() and not exe.exists() and sha(history) == before
        print(
            "Missing runtime, locked exe, upgrade, self-test, uninstall and history passed"
        )
