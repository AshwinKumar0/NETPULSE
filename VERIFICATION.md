# Licensing and verification

Original NETPULSE source is MIT licensed. The 1.5.2-r3 downloads predate the license change and were imported from a local build. Their tagged snapshot contains the earlier notice. Keep third-party notices with distributions. Never publish real network evidence.

## Four different questions

| Question | Evidence |
|---|---|
| Who may use the code? | [LICENSE](LICENSE) grants MIT permissions for original NETPULSE code. [GitHub licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository) explains repository licensing. |
| Who signed this commit? | Configure an authorized maintainer's SSH or GPG signing key in GitHub, sign future commits with `git commit -S`, then verify the badge. See [GitHub commit verification](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification). This local baseline is unsigned. |
| Did the downloaded bytes change? | Compare SHA-256 with the [recorded hashes](docs/SHA256SUMS.txt) obtained through a trusted independent channel. An attacker could replace a file and the checksum beside it. |
| Who published the Windows executable? | A trusted publisher signature on the app and setup, checked using [Microsoft SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool). Both supplied executables are unsigned. |

## Verify the downloads

Run from Release. Compare the manifest itself against the trusted copy first.

```powershell
Get-Content .\SHA256SUMS.txt | ForEach-Object {
    $expected, $file = $_ -split '  ', 2
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256 -ErrorAction Stop).Hash -ne $expected) {
        throw "Checksum mismatch for $file"
    }
    Write-Output "Matched $file"
}
Get-AuthenticodeSignature .\NetPulse-Setup-1.5.2-r3.exe
```

## Before wider distribution

Confirm the owner's legal identity, contributor rights, design permissions, trademarks and dependency terms. [Bundled notices](docs/THIRD-PARTY.txt) include DB-IP, IPtoASN, frontend and Python dependencies. Resolve the proxy_tools discrepancy between its MIT metadata and upstream BSD text. Keep applicable notices with every distribution. Obtain appropriate legal review before changing distribution terms.

Obtain a trusted code-signing identity for the publisher. Keep keys in an approved protected signing service or hardware. Sign and timestamp the inner executable first, rebuild both packages, sign and timestamp the installer, then verify both signatures and certificate chains. Generate new hashes after signing. Repeat clean-machine tests on the final files. Signing does not guarantee Windows reputation or eliminate every warning.

See [GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases) for distributing built assets separately from source.

See [Windows packaging and verification for 1.5.5](docs/WINDOWS-PACKAGING.md) for the current candidate.
