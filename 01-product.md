# NetPulse product requirements

NOC engineers need to explain application complaints quickly and give providers reproducible evidence. ISP managers need to see affected services, trends and uncertainty. The long-term goal includes commercial deployment. Engineering decisions should also be documented so the owner can learn from the rebuild.

## Primary workflow

An engineer receives a YouTube buffering complaint. They select the application group, confirm the active interface and run a check. NetPulse tests the main site and relevant delivery endpoints, compares the observations with references and history, then shows likely causes and next steps. The engineer reviews a redacted escalation report. Management sees the same run summarized by impact and evidence quality.

## Confirmed scope

| ID | Requirement |
|---|---|
| P01 | Windows installer and portable builds for a dedicated NOC computer and engineers’ laptops. Automate dependency checks, setup, defaults and upgrades. All users have full access without an application login. |
| P02 | Manual and scheduled Quick, Standard and Deep checks. Allow adaptive investigation, timeouts, concurrency and sample limits. Closing the application stops monitoring. No service or tray monitoring after exit. |
| P03 | Support streaming, social media, gaming, banking, business, cloud, CDN, DNS and custom targets. Manage groups and per-target overrides in the GUI. Import and export Excel, CSV and YAML. Preserve local changes when updating built-in lists. |
| P04 | Check host and LAN conditions, IPv4 and IPv6, DNS, paths, application endpoints, transport and throughput. Include manual and automatic bandwidth controls and off-peak scheduling. See [methodology](03-diagnostics.md). |
| P05 | Observe the active route in a multi-upstream BGP environment. Estimate provider identity from the probe initially. Router integration is future scope. No forced upstream selection or comparison across forced routes. |
| P06 | Combine deterministic rules, statistical baselines and optional AI assistance. Rank hypotheses, show confidence and contrary evidence, recommend confirmation and escalation steps. Core analysis works offline. |
| P07 | Local SQLite history with configurable retention. Support future optional central synchronization and a web dashboard. |
| P08 | Unified customizable technical and management views. Export branded JSON, Excel and PDF reports for engineering, management, providers and customers, including run comparisons and automatic external redaction. |
| P09 | Configurable dashboard, Windows, email, Telegram, Teams and Slack notifications. Support Information, Warning, Critical and Service Outage levels, repeated-failure confirmation and recovery events. |
| P10 | Basic and advanced settings, automatic defaults, ISP profiles, import/export, validation, rollback and factory reset. |

## Limits

A result describes the tested computer, path, endpoints and time window. An endpoint download cannot establish actual video buffering or subscriber-wide impact. Playback simulation is outside current scope. Distinguish unavailable tests from successful ones.

## Success measures

Track time to first useful evidence, false alarms on healthy scenarios, reproducibility of verdicts and time to produce a redacted report. Establish targets from pilot runs before release.

## P11 — Incident learning (Q43)

Search incidents and linked runs by destination, upstream provider, route, date and resolution. Engineers can record confirmed causes, supporting evidence, corrective actions and outcomes, and rate individual conclusions correct, partially correct or incorrect. Highlight recurring patterns and suggest actions from similar resolved cases with links to the originals. Report accuracy by rule version and propose evidence-backed improvements. Require explicit human approval before applying any proposed rule change.

## P12 — Offline diagnostics (Q44)

Continue every locally available check during an outage. Keep IP-to-ASN and operator data, prior DNS answers, observed paths and troubleshooting guidance available locally. Label cached information separately from live results. Refresh reference databases automatically when connectivity returns while NetPulse is open. Support manual file updates in restricted environments. Closing NetPulse stops update work.

## P13 — Network interface selection (Q45)

Automatically detect the active interface and default route. Let engineers select an available adapter and, for supported tests, a source IP. Save preferences per network profile. Identify VPNs, virtual adapters and conflicting default routes. Display link speed, addresses, gateway, DNS and MTU. Flag measurements potentially affected by interface changes during a run.

## P14 — Windows privileges (Q46)

Start with standard user permissions. Display available, restricted and unavailable tests. Explain why a selected test needs administrator privileges before requesting elevation. Request elevation only when required for that test. If declined, continue all permitted diagnostics. Application access remains login-free.

## P15 — Logging and support (Q47)

Keep application errors, warnings and operational events separate from network diagnostic logs. Support Error, Warning, Information and Debug levels. Preserve raw measurements and test outputs independently of log verbosity. Automatically rotate and compress older logs. Provide an advanced troubleshooting console for engineers and developers and one-click local export of a support bundle containing relevant logs, configuration and diagnostic evidence. Automatically redact sensitive information before export.

## P16 — Software updates (Q48)

For installed and portable builds, automatically check for releases when online while NetPulse is open. Default to Stable and offer Beta by explicit selection. Notify users and show release notes. Support offline update packages. Require user approval before installation and verify package authenticity and integrity for both delivery methods. Automatically back up before upgrading, preserve settings, profiles, customizations and diagnostic history, and support rollback after a failed upgrade.

## P07 clarification — Local storage (Q49)

Store all diagnostic data locally by default for installed and portable builds. Future centralized synchronization remains optional and off by default. This decision concerns storage. It does not authorize external sharing or change the redaction requirements for reports and support bundles.

## P17 — Responsive workspaces (Q55)

Support small laptops, desktops, ultrawide and 4K displays. Adapt automatically to available window space and display scaling. Provide Compact, Standard, Advanced and Full-Screen NOC modes. Users can drag, resize, collapse and detach panels across monitors. Apply a consistent modern design system. Plan tablet and mobile browser layouts for the future web dashboard.

## Application endpoint management (Q60)

Provide predefined lists and manual editing. Resolve configured domains dynamically, track changing addresses and discover candidate endpoints through application-specific diagnostic requests. Distinguish verified endpoints from candidates. Track CDN assignments over time and flag changes associated with degraded performance. Periodically refresh curated definitions while preserving user customizations.

## Historical performance baselines (Q68)

Learn expected behavior independently by destination and application, separating address families, interfaces and connection types. Account for time of day and day of week. Use rolling medians, percentiles and median absolute deviation (MAD). Exclude outages and abnormal samples from healthy baselines. Require sufficient comparable history before enabling dynamic thresholds. Preserve predefined thresholds as fallback. Detect slow degradation and support engineer review, freeze and reset.

## P04 and P13 delivery note · v0.5.0

The portable preview automatically records Windows route selection, local gateway samples, adapter health counters, processor and memory use, DNS servers and possible proxy or tunnel effects. It keeps the original diagnostic budget. Manual adapter binding, saved interface profiles and automatic MTU investigation remain future work.
