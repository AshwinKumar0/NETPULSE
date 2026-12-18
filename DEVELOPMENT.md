> Historical engineering notes. Start with [current setup](CONTRIBUTING.md). Older commands below may contact external hosts or name archived builds.

# Building NetPulse on Windows

Use Python 3.12 and Node 24 with npm. Run from the project root in PowerShell.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-lock.txt
Push-Location prototype
npm.cmd ci
npm.cmd run live
Pop-Location
.\.venv\Scripts\python desktop.py
~~~

The production entry point is prototype/live.tsx. The separate prototype/app.tsx only generates the historical mockup. No simulation code is imported into the desktop entry point.

## Checks

~~~powershell
.\.venv\Scripts\python -m pytest -q tests
.\.venv\Scripts\python design/verify_schema.py
.\.venv\Scripts\python desktop.py --self-test
.\.venv\Scripts\python tests/desktop_smoke.py
.\build-portable.ps1
~~~

The desktop smoke test runs a real example.com check inside a hidden WebView2 window, opens History and substitutes a temporary path for the native save dialog to verify exported JSON. The self-test uses a separate temporary database and does not start a diagnostic. The build produces a timestamped one-folder executable in dist and runs the startup test.

Packaging and live checks were exercised on this Windows machine. A clean machine without WebView2, localization and a real dual-stack connection remain to be tested. The API tests use controlled dual-stack fixtures. The FastAPI test client emits a dependency deprecation warning for httpx.

## Version 0.2

The bundled resources/asn.sqlite is a reference snapshot built from [IPtoASN](https://iptoasn.com/data/ip2asn-combined.tsv.gz). To reproduce in a fresh project, place the combined gzip at build/asn.gz and run design/import_asn.py with the project Python. The importer refuses to overwrite an existing snapshot. Refreshes require a new package. The lookup uses public addresses only and no external API.

The embedded test accepts quick, standard or deep as its optional argument. Tests use a temporary SQLite store. Run design/archive.py with the new build folder as the argument before opening the app to assemble the ZIP. The script refuses previously used data folders and existing ZIP filenames.

The v0.2 build passed 25 automated tests. Both Standard and Deep were verified live using the source desktop runner with WebView2, including history retrieval and JSON export to a substituted save path. The packaged self-test separately verifies the DNS backend, ASN mapping, local API and embedded startup.


## Version 0.3

Run tests/desktop_smoke.py standard --compare with the project Python for a live two-run comparison of example.com with example.org. The reference is otherwise blank by default. The test uses temporary storage. The distribution build still uses the v1 schema. New runs use the analysis-3 rules version. Historical timing samples and summaries are frozen in the run context on completion.

The 30-day window and 30-run maximum are display and storage bounds for this preview. They are not diagnostic thresholds. Unknown interfaces and mismatched targets cannot contribute to the historical performance summary. A matching adapter name cannot prove that the laptop was on the same physical network.


## Version 0.3.1

The startup test verifies the default target and enabled Run check button without network activity. Use the packaged NetPulse.exe with --live-test for an explicit live regression against example.com. The test clicks the default Run check without changing the field, checks completion in the desktop UI and verifies a single SQLite run containing DNS, ping and HTTPS observations in a disposable directory. It does not modify user history. The desktop smoke test additionally checks empty-field validation and recovery.

## Version 0.3.2

The desktop comparison in prototype/reference.tsx reads reference_comparison from Store.get. netpulse/reference.py pairs the final target HTTPS observation with the reference for each IP family. DNS timings cover the system lookup across families. The app generates an explanation when a saved check opens. It preserves the original wording of older generic findings in the JSON export and leaves existing SQLite records unchanged.

Run tests/test_reference.py with pytest for the comparison rules. Run tests/desktop_smoke.py standard --compare with the project Python to exercise the two site columns, technical measurements, history and JSON export in WebView2.

## Version 0.3.3

New runs use analysis-4 and retain schema v1. The initial observation still describes the original HEAD request. Its detail.follow_up records any additional requests in order, with final_status or a stop_reason. Each reference_comparison item lists target_original and reference_original plus target_final and reference_final results. The timing bars and direct historical baseline continue to use only original measurements.

tests/test_follow_up.py exercises redirect and method changes, address restrictions, timeouts, size limits, older reports and saved comparison results with controlled responses. tests/desktop_smoke.py standard --compare repeats the saved comparison through the desktop button.

## Version 0.4.0

The portable build requires resources/city.mmdb and resources/asn.mmdb from the DB-IP Lite monthly downloads. Run the following only if building from a clean source folder without the two baseline databases. The downloader checks the publisher's checksum over decompressed data and validates the metadata and sample lookups before replacement.

~~~powershell
.\.venv\Scripts\python -c "from netpulse.atlas import BUNDLE, refresh; [refresh(BUNDLE,k) for k in ('city','asn') if not (BUNDLE/(k+'.mmdb')).exists()]"
~~~ 

NetPulse stores updates in data/atlas. DB-IP supplies the mapping used for new network summaries. IPtoASN remains the raw trace snapshot and fallback. The portable archive includes license notices. The live build in prototype/live.cjs bundles local flags, time zones and country outlines into the same HTML as the desktop UI. The map requests no external tiles.

Schema v1 is unchanged. Store.finish freezes the network summary inside the local run context. Store.get returns it as network, or constructs a current offline view for earlier reports. The optional verify_online flag on a new run allows extra RIPEstat queries. Query failures leave local results intact. To exercise both sites, desktop export formats and traceroutes in temporary storage, use tests/desktop_smoke.py deep --compare.

## Version 0.5.0

Windows IP Helper supplies routes and per-interface DNS through netpulse/windows_network.py. netpulse/local_check.py uses the existing cancellable ping adapter and psutil. The controller records local_start, local_route, gateway_icmp and local_end observations in SQLite v1. The context stores the local summary at finalization and the API exposes it as local. Earlier rows remain intact. No schema migration or background service is required. Roll back by reopening the previous build with its own original history. Keep later data separate.


Version 0.6.0 keeps SQLite v1. New observations include DNS metadata and certificate summaries. Deep adds tls and reference_tls observations. The profile snapshot records the expiry warning window. The live UI retains the older DNS table for historical reports. Roll back by reopening the previous portable folder with its own history.
