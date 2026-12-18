"""Build from the verified, data-free portable ZIP. Run from the repository root."""

import hashlib
import subprocess
import sys
import zipfile
from importlib import metadata
from pathlib import Path

root = Path("dist/release-152-r3")
app = root / "NetPulse"
archive = Path("dist/shift-152/NetPulse-1.5.2-Windows.zip")
with zipfile.ZipFile(archive) as z:
    assert not any(p.lower().startswith("netpulse/data/") for p in z.namelist())
    assert (
        z.read("NetPulse/_internal/netpulse/ui.html")
        == Path("netpulse/ui.html").read_bytes()
    )
    assert not app.exists(), "Use a fresh staging folder"
    z.extractall(root)
(app / "Quick start.txt").write_bytes(Path("QUICKSTART.md").read_bytes())

with (app / "Third party notices.txt").open("a", encoding="utf8") as notices:
    print(
        "\nPython runtime and development environment notices (some components are build-only)",
        file=notices,
    )
    print(
        (Path(sys.base_prefix) / "LICENSE.txt").read_text(encoding="utf8"), file=notices
    )
    for dist in sorted(metadata.distributions(), key=lambda d: d.name.lower()):
        licenses = [
            f
            for f in dist.files or []
            if ".dist-info/" in str(f)
            and f.name.lower().startswith(("license", "copying", "notice", "licence"))
        ]
        if dist.name == "proxy_tools":
            print(
                "proxy_tools",
                dist.version,
                "Package metadata:",
                dist.metadata["License"],
                file=notices,
            )
            print(
                Path("proxy-tools-LICENSE.txt").read_text(encoding="utf8"), file=notices
            )
        elif not licenses:
            print("Review missing license file", dist.name)
        for f in licenses:
            print("\n", dist.name, dist.version, f.name, file=notices)
            print(
                dist.locate_file(f).read_text(encoding="utf8", errors="replace"),
                file=notices,
            )
files = list(app.rglob("*"))
with Path("build/setup-remove.nsh").open("w", encoding="utf-8-sig") as f:
    for p in sorted(files, key=lambda p: len(p.parts), reverse=True):
        cmd = "RMDir" if p.is_dir() else "Delete"
        print(cmd, '"$INSTDIR\\' + str(p.relative_to(app)) + '"', file=f)
subprocess.run(["build/setup-tools/makensis.exe", "/V2", "setup.nsi"], check=True)
exe = root / "NetPulse-Setup-1.5.2-r3.exe"
(root / "SHA256.txt").write_text(
    hashlib.sha256(exe.read_bytes()).hexdigest() + "  " + exe.name + "\n"
)
