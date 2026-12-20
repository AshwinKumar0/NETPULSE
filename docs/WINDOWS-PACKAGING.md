# Windows packaging for 1.5.5

This branch builds unsigned evaluation packages. The public release remains 1.5.4.

## Run the workflow

Open Actions → NETPULSE review → Run workflow. Select the candidate branch and verify its commit. Pull requests run the review and regression jobs only. Manual runs add a Windows packaging job after both jobs pass.

Download the unsigned test artifact from the successful run within seven days. Extract the outer artifact first. Compare both inner downloads against SHA256SUMS.txt with Get-FileHash. Extract the entire portable ZIP to a writable directory before starting NetPulse.exe. Windows application policy can block either download. Leave security controls enabled.

## What the job checks

- Restore pinned lookup data and verify the previous portable ZIP by digest.
- Build the UI and Windows app. Start the executable extracted from the new ZIP with --self-test, which uses local data and a hidden WebView.
- Compile Setup and produce checksums. Use an isolated installer variant to check missing WebView2, file locks, an upgrade with synthetic SQLite history and uninstall.
- On a disposable GitHub runner only, exercise the actual silent installer, installed startup, uninstaller and preservation of a marker across installation over a 1.5.4 portable folder. This approximates an upgrade without an existing 1.5.4 registry entry.
- Upload only the installer, ZIP and checksums on success. The workflow has no release publishing step or repository write permission.

## Future signing

Use a fresh checkout on a trusted Windows build machine with the workflow prerequisites, PowerShell 7, Windows SDK SignTool on PATH and a hardware-backed or managed signing key accessible through the current user's Windows certificate store. Keep private keys off GitHub runners handling contributor code.

Set NETPULSE_CERT to the 40-character certificate thumbprint for the entire build. The thumbprint selects the certificate. File and RFC 3161 timestamp digests use SHA-256. Set NSIS to the full path of makensis.exe and NETPULSE_PYTHON to the Python interpreter. Run build-portable.ps1 and then make_setup.py only if the first command succeeds. Use fresh staging directories for every attempt.

Signing checks the app and bundled EXE, DLL and PYD files, retaining valid vendor signatures. NSIS signs the uninstaller before embedding it, then the build signs Setup. The helper rejects unexpected signers, invalid signatures and missing timestamps. Successful signing remains untested until a certificate is available.

Before authorizing distribution, verify signatures on the final extracted and installed binaries and repeat the tests on clean supported Windows desktops with WebView2 and security controls enabled. Check the interactive installer and a real installed upgrade. Never promote an unsigned test artifact as verified software.

## Test record

[Windows run 50605869552](https://github.com/AshwinKumar0/NETPULSE/actions/runs/50605869552) passed on dc9c7ef. All 184 Python tests passed. The extracted portable app started, the isolated installer checks preserved synthetic history, and the actual silent installer passed clean install, overlay upgrade, startup and removal. These results cover the Windows Server 2022 runner. Consumer Windows Smart App Control and publisher trust remain unverified.
