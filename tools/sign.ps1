param([Parameter(Mandatory)][string]$File)
$ErrorActionPreference = 'Stop'
if ($env:NETPULSE_CERT -notmatch '^[0-9a-f]{40}$') { throw 'Expected certificate thumbprint' }
signtool.exe sign /sha1 $env:NETPULSE_CERT /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 $File
if ($LASTEXITCODE) { throw "Signing failed for $File" }
$s = Get-AuthenticodeSignature -LiteralPath $File
if ($s.Status -ne 'Valid' -or !$s.TimeStamperCertificate -or $s.SignerCertificate.Thumbprint -ne $env:NETPULSE_CERT) {
    throw "Untrusted, unexpected or untimestamped signature on $File"
}
