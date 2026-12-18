"""Assemble a fresh portable preview, excluding any local run data."""

from importlib.metadata import distributions
from pathlib import Path
from shutil import copyfile
from sys import argv
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(argv[1]).resolve()
if (
    root.name != "NetPulse"
    or not (root / "NetPulse.exe").is_file()
    or (root / "data").exists()
):
    raise SystemExit("Expected a new build without saved history.")
copyfile("QUICKSTART.md", root / "Quick start.txt")
with (root / "Third party notices.txt").open("w", encoding="utf8") as out:
    print(
        "IPtoASN https://iptoasn.com/ PDDL 1.0 https://opendatacommons.org/licenses/pddl/1-0/",
        file=out,
    )
    print(
        "IP geolocation and ASN data by DB-IP (https://db-ip.com), City Lite and ASN Lite, CC BY 4.0 https://creativecommons.org/licenses/by/4.0/. Original databases distributed unmodified. Maps use Natural Earth public domain data. Optional verification by RIPEstat, including GeoLite data created by MaxMind, available from https://www.maxmind.com.",
        file=out,
    )
    for name in [
        "world-atlas",
        "topojson-client",
        "d3-geo",
        "d3-array",
        "internmap",
        "flag-icons",
        "tz-lookup",
        "@fontsource-variable/inter",
        "react",
        "react-dom",
        "scheduler",
        "lucide-react",
    ]:
        p = next((Path("prototype/node_modules") / name).glob("LICENSE*"))
        print(name, p.read_text(encoding="utf8"), sep="\n", file=out)
    for dist in distributions():
        for f in dist.files or []:
            if (
                f.name.lower().startswith(("license", "notice", "copying"))
                and f.locate().is_file()
            ):
                print(
                    dist.name,
                    f.locate().read_text(encoding="utf8", errors="replace"),
                    sep="\n",
                    file=out,
                )
archive = Path(argv[2]) if len(argv) > 2 else root.parent / "NetPulse-portable.zip"
with ZipFile(archive, "x", compression=ZIP_DEFLATED) as z:
    for p in root.rglob("*"):
        if p.is_file():
            name = p.relative_to(root.parent).as_posix()
            if name.startswith("NetPulse/data/") or name.endswith("history.sqlite"):
                raise RuntimeError("Unexpected local history")
            z.write(p, name)
with ZipFile(archive) as z:
    assert z.testzip() is None and "NetPulse/NetPulse.exe" in z.namelist()
    assert "NetPulse/_internal/resources/asn.sqlite" in z.namelist()
    assert all(
        "NetPulse/_internal/resources/" + k + ".mmdb" in z.namelist()
        for k in ("asn", "city")
    )
    print(len(z.namelist()), archive.stat().st_size)
