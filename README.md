# NETPULSE

**Find out why a website failed from one Windows computer, then take the evidence into a support ticket.**

Windows x64 · 1.5.2 · Setup revision 3 · Private pilot candidate · Unsigned

[Install](#install-on-windows) · [Read a result](#read-a-result) · [Project plan](PROJECT-PLAN.md) · [Start a branch](CONTRIBUTING.md) · [Verify a release](VERIFICATION.md)

![NETPULSE Command Center with simulated monitored websites](docs/command.png)

*The screenshots show the running interface with synthetic readings. No customer systems were measured.*

## A shift in four steps

| Where | What to do | What you learn |
|---|---|---|
| **Command Center** | Select a website and press **Run check**, or choose **New check** for another host. | Which service needs attention. One-time checks keep your monitors unchanged. |
| **Diagnostics** | Read the named result and its findings. Open **View attempts** or **Evidence**. | Whether the name resolved, the host replied and the web request succeeded. |
| **Incidents** | Look for earlier failures and recovery. | Whether the problem recurred or affected multiple monitored sites. |
| **Reports** | Reopen **Saved checks**, then choose an export. | What to send to support or management. Review it before sharing. |

**Quick** is a first look. **Standard** adds more samples and comparisons. **Deep** investigates paths in more detail. Each mode has limits. A URL entered in New check tests the HTTPS host, ignoring the path and query. It does not reproduce a sign-in, a video stream or a particular page.

## Read a result

![Simulated result for portal.example.test with different IPv4 and IPv6 responses](docs/diagnostics.png)

In this example the same host responded differently over two network protocols.

| Evidence | Interpretation | Next step |
|---|---|---|
| IPv4 returned **503** after 845.07 ms to first byte | A web responder was reachable and reported service unavailable. | Check that endpoint and any intermediary. |
| IPv6 returned **200** after 97.5 ms | This request succeeded over IPv6. | Compare the two addresses and repeat during the incident. |
| One ping timed out | The computer received no echo reply. HTTPS still responded. | Check additional attempts before declaring packet loss. |
| A dash in TCP or TLS | No timing was recorded. | Treat it as unknown. A skipped check is not a failure or a pass. |

A completed run can contain failures. One probe cannot establish an ISP-wide outage. ASN and location estimates describe network registration and approximate geography.

## Install on Windows

Get the files from the owner's private **Release** folder or the private repository's **Releases** page once uploaded. [Verify the SHA-256 hashes](VERIFICATION.md) first.

| Choose | File | Instructions |
|---|---|---|
| Installer | `NetPulse-Setup-1.5.2-r3.exe` | Close NETPULSE, run Setup and open it from Start. |
| Portable | `NetPulse-1.5.2-Windows.zip` | Extract the whole folder and run `NetPulse/NetPulse.exe` alongside `_internal`. |

Both need WebView2 and Windows network utilities. No separate Python or Node installation is required for these downloads. Both executables are unsigned. Only use an authorized copy and follow your organization's software policy.

**Before opening the app**, confirm monitoring is permitted. A normal launch can contact example.com and example.org. Pause monitoring when needed. Closing the app stops it. History and settings stay in the local data folder. Uninstall preserves that folder. [Quick start](QUICKSTART.md) explains backups and settings.

JSON contains detailed network information. ISP text withholds some private addresses but can contain identifying details. Management HTML names monitored services. Keep all three out of Git.

## How it works

```mermaid
flowchart LR
  UI[React interface in WebView2] --> API[Local FastAPI session]
  API --> P[Python checks]
  P --> E[Measurements and exclusions]
  E --> A[Rules and historical comparisons]
  A --> DB[(Local SQLite)]
  DB --> UI
  DB --> R[JSON · Support TXT · Management HTML]
```

## Where development stands

**Six original phases** · One core workflow delivered · Four phases have open acceptance work · One formal pilot pending. These are phase counts, not a percentage of engineering effort.

[Original requirements](01-product.md) · [Phase status and all 17 requirements](PROJECT-PLAN.md) · [Original decisions](DECISIONS.md) · [Agent workflow](AGENTS.md) · [Release evidence](RELEASE-HANDOFF.md)

**Private project.** Only authorized reviewers and contributors may use this source. See [LICENSE](LICENSE) and [third-party notices](docs/THIRD-PARTY.txt).
