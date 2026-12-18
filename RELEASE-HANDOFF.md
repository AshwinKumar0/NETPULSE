# NetPulse 1.5.2 Windows x64 candidate

Work in the private NetPulse clone. See CONTRIBUTING.md and VERIFICATION.md. Original local build paths below are historical and excluded from Git. Leave Network_Troubleshoot and earlier portable builds untouched. Read AGENTS.md. Use synthetic or saved reports only for diagnostics.

## Delivery
Share dist/release-152-r3/NetPulse-Setup-1.5.2-r3.exe and SHA256.txt only. The installer is unsigned. Requires WebView2 and Windows network utilities. Installs per user under LocalAppData/Programs/NetPulse. Normal launch can run monitoring against example.com and example.org. Review destination permissions before launching. Report exports may include private network details. Command Center checks preserve monitored targets. Diagnostics can change them.

## Evidence
Production setup silently installed to a fresh build/release-test-152 directory on the development machine. No data folder on install. Start shortcut and uninstall registration present. Installed offline self-test passed. Same-version reinstall and uninstall preserved a marker in data. Uninstall removed binaries, shortcut and registration. No user databases included. See design/shift-workflow/index.html for previous UI review. Wheel zoom removed in 1.5.2. Two themes and widths ran across 50 views. Previous backend suite passed 180 tests.

## Setup revision 3
The application payload remains 1.5.2. Setup checks WebView2 registry entries and executable write locks. Quick start covers one-time checks and export privacy. Added Python and dependency notices. proxy_tools reports MIT in metadata while upstream LICENSE.txt says BSD. Both are recorded. Review before public release.
 
The existing installed copy was kept untouched. tests/setup_smoke.py compiles a separate registration and shortcut with compression disabled, simulates missing WebView2 by querying an absent key, and exercises a locked executable, staged previous payload upgrade, offline self-test, registration and uninstall. Synthetic SQLite history remained identical. Verified SHA256 for the release EXE. The exact compressed revision 3 was not installed over the user's copy.
 
tests/workflow_smoke.py used disposable history and the Windows Save As dialog with a test output directory. Cancel, JSON, support TXT and management HTML passed. Support and management saves invoked the bridge directly. JSON is detailed and support text is not anonymous. Existing tests check withholding local gateway, DNS, source and private hop addresses. 180 offline tests, incident smoke and lint passed.
 
## Remaining gates
1. Run the exact installer interactively on clean Windows 10 and 11 x64 standard accounts with and without WebView2, check DPI, startup, permissions, interrupted upgrade, rollback and uninstall. No clean guest was available. Do not use the CML VM. Prepare signed builds with authorized publisher credentials and repeat checks. Neither local certificate store had a signing certificate.
2. Review third-party notices, complete controlled scenario coverage in 06-roadmap.md and 07-quality.md and run a pilot with authorized operators. Test real-world classifications and report privacy before wider distribution.
 
## Build
setup.nsi and make_setup.py package the verified 1.5.2 ZIP from dist/shift-152. NSIS 3.0.4.1 compiler in build/setup-tools was checked against app-builder-lib 24.13.3 SHA512. Run .venv/Scripts/python make_setup.py in a fresh staging path. For the next version update paths and versions first. Never package local data, design captures or the entire workspace.
