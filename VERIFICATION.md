# Private repository, licensing and verification

## Repository owner checklist

1. Create an **empty private** GitHub repository called NetPulse. Do not initialize it with another README or license. Review the local main branch first. This kit does not grant GitHub access.
2. From the NetPulse folder, after authorization, connect the empty repository and push only main. Replace OWNER with the account or organization name.

```powershell
git remote add origin https://github.com/OWNER/NetPulse.git
git remote -v
git push -u origin main
```

3. Restrict access to approved people and tools. Give reviewers read access where possible. Require pull requests and independent review on main where the account supports it. Avoid giving an agent admin access, publisher keys or export credentials.
4. After checking distribution rights, create a private **pre-release** for the archived candidate. Attach the setup EXE, portable ZIP, Third party notices.txt and SHA256SUMS.txt from the separate Release folder. The code snapshot was assembled after these binaries were built. Identify the files as imported artifacts. Do not claim a CI build or signed provenance for them.
5. Keep real traces, exported HTML, local data, personal screenshots and the handoff bundle out of issues and Git. Give agents only the source and necessary approved resources.

## Four different questions

| Question | Evidence |
|---|---|
| Who may use the code? | [LICENSE](LICENSE) reserves original rights for private authorized work. [GitHub licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository) explains repository licensing. |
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
