$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = if ($env:NETPULSE_PYTHON) { $env:NETPULSE_PYTHON } else { Join-Path $PSScriptRoot '.venv\Scripts\python.exe' }
Push-Location prototype
try {
    npm.cmd run live
    if ($LASTEXITCODE) {throw 'React build failed'}
} finally { Pop-Location }
& $python -m pytest -q tests
if ($LASTEXITCODE) {throw 'Python tests failed'}
# Always choose a new output path. Previous portable folders may contain user history.
$output = Join-Path $PSScriptRoot ('dist\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
& $python -m PyInstaller --name NetPulse --onedir --windowed --distpath $output --add-data "design/001.sql:design" --add-data "netpulse/ui.html:netpulse" --add-data "resources/asn.sqlite:resources" --add-data "resources/city.mmdb:resources" --add-data "resources/asn.mmdb:resources" --collect-submodules maxminddb --hidden-import uvicorn.loops.asyncio --hidden-import uvicorn.protocols.http.h11_impl --hidden-import uvicorn.lifespan.on --collect-submodules dns.rdtypes --copy-metadata httpx2 --copy-metadata httpcore2 --copy-metadata h2 --copy-metadata cryptography --hidden-import dns.dnssecalgs --collect-submodules httpx2 --collect-submodules httpcore2 --hidden-import dns._asyncio_backend --hidden-import dns.win32util --exclude-module pytest --exclude-module httpx --exclude-module tkinter desktop.py
if ($LASTEXITCODE) {throw 'Portable build failed'}
$exe=Join-Path $output 'NetPulse\NetPulse.exe'
$app = Split-Path $exe
Copy-Item LICENSE $app
Copy-Item QUICKSTART.md "$app/Quick start.txt"
Copy-Item docs/THIRD-PARTY.txt "$app/Third party notices.txt"
if ($env:NETPULSE_CERT) {
    Get-ChildItem $app -Recurse -File -Include *.exe,*.dll,*.pyd | ForEach-Object {
        $status = (Get-AuthenticodeSignature $_.FullName).Status
        if ($status -eq 'NotSigned') { & ./tools/sign.ps1 $_.FullName }
        elseif ($status -ne 'Valid') { throw "Invalid vendor signature $_" }
    }
}
$release = 'dist/release-155'
New-Item -ItemType Directory $release | Out-Null
if (Test-Path "$app/data") { throw 'Unexpected data folder' }
$zip = "$release/NetPulse-1.5.5-Windows.zip"
[IO.Compression.ZipFile]::CreateFromDirectory($app, (Join-Path $PSScriptRoot $zip), 'Optimal', $true)
Expand-Archive $zip "$output/check"
$exe = "$output/check/NetPulse/NetPulse.exe"
$check=Start-Process -FilePath $exe -ArgumentList '--self-test' -WindowStyle Hidden -PassThru -Wait
if($check.ExitCode -ne 0){throw "Startup test failed for $exe"}
Write-Output "Verified $exe"
