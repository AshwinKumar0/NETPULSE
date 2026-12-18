# Interface specification

P03 and P08–P10. Use a blue and cyan NOC theme, light and dark modes, Windows theme detection and configurable ISP branding. Provide keyboard navigation and text labels alongside status colors.

## Proposed desktop layout

~~~text
NetPulse   [Profile] [Interface] [Mode]  [Run] [Stop]  [Settings]
Overview | Live Diagnostics | Results | Network Path | History | Reports
----------------------------------------------------------------------
Run state     Probe and time range     Affected services     Unknowns
----------------------------------------------------------------------
Filters       Sortable destination table          Selected evidence
              Service | Family | Status | RTT     Facts and limitations
              DNS | TLS | Loss | Confidence       Next confirmation
----------------------------------------------------------------------
Progress      Remaining test budget               Last saved run
~~~

| View | Primary action |
|---|---|
| Overview | Review trends, impacted groups, coverage and incomplete runs. Show probe scope alongside management summaries. |
| Live Diagnostics | Choose a group or custom target, inspect planned tests and bandwidth limits, start or stop. |
| Results | Filter by status and family, expand raw evidence, compare hypotheses and follow recommendations. |
| Network Path | Inspect hop, ASN, operator, uncertain segments and route changes. Keep missing hops visible. |
| History | Compare matched runs and inspect changes in configuration, route and endpoint selection. |
| Reports | Select audience, format and branding. Preview external redaction and export the selected run. |

Allow panel rearrangement and layout reset. Management and technical views share data and permissions. No login gate.

## First launch and failure states

Detect capabilities, initialize storage, load defaults and offer optional ISP mapping. Explain unavailable tests without blocking unrelated checks. With no history, display baseline availability. On cancellation retain partial evidence. When switching reports, bind every export action to the selected run and clear stale file links.

Basic settings cover profiles, schedules, targets and notifications. Advanced settings expose thresholds, resolver options, concurrency, sampling, bandwidth and retention. Preview import changes, validate before saving and allow restoring the last valid revision.

## Incident workflow (Q43)

From Results, link a finding to a new or existing incident. In History, search related cases, compare evidence, record the verified cause and fix, and review each conclusion. Show review coverage alongside accuracy in Overview. In advanced settings, show proposed rule changes, supporting cases and test results with explicit approval and rejection actions.

## Offline presentation (Q44)

Show live, cached and unavailable labels beside each result. Display observation time, age and source with cached values. Offer offline troubleshooting guidance in Results. In Settings show reference versions, last successful update, refresh errors and a manual file import with a version preview.

## Interface selector (Q45)

Default to Automatic. Show adapter type, link speed, addresses, gateway, DNS, MTU and VPN or virtual status. Surface conflicting default routes. Offer source addresses belonging to the selected adapter for supported tests. Save preferences per profile. Show affected measurements when the interface changes.

## Permission prompts (Q46)

Show Available, Restricted or Unavailable in the test list. Before requesting elevation, name the test, explain the requested operation and show what evidence will be missing if skipped. Offer a choice to continue without it.

## Troubleshooting console (Q47)

Offer an advanced console with filters for stream, severity, time and run ID. Link diagnostic entries to their original evidence. Provide a one-click action to save a redacted support bundle for the selected run locally. Show the saved location and any omitted items. Export does not transmit the bundle.

## Software updates (Q48)

Show installed version, selected channel, last check and available release notes. Default to Stable. Offer Beta opt-in, manual checking and offline package selection. Show the target version before asking for approval. Let users defer without disrupting diagnostics. Report verification, backup and rollback outcomes.

## Adaptive workspaces (Q55)

Base layout on available window space after scaling. Adapt within the selected mode, preserving the active run, selection and filters. Proposed behavior by mode follows.

| Mode | Layout |
|---|---|
| Compact | Collapse navigation and open evidence on demand. Keep run controls and status visible. |
| Standard | Pair a sortable results table with a collapsible evidence panel. |
| Advanced | Show charts, measurements and evidence side by side when space permits. |
| Full-Screen NOC | Prioritize service status, alerts and trends with large type and an obvious exit control. |

Use shared typography, spacing, status labels and focus indicators across modes and themes. Provide keyboard alternatives for moving, resizing and docking panels. Restore detached windows within visible monitor bounds. If a monitor is disconnected, return affected panels to the main workspace. Provide a reset layout action.

For future mobile and tablet web views, prioritize touch controls, summaries and progressive disclosure. Do not require hover or multi-window support.

## NetPulse visual design system (Q56)

Combine information-dense monitoring charts, clean layouts and typography, subtle transitions and live network telemetry. Retain the blue and cyan identity in dark and light themes. Use one visual language across engineering and management views.

Proposed design rules for the first dashboard

- Lead with affected services, test coverage and run status. Keep supporting measurements and route evidence within reach.
- Align numeric columns with tabular digits. Label chart units, time windows and the last update. Show missing samples as gaps.
- Pair colors with text and icons. Distinguish a confirmed service problem from an uncertain cause.
- Keep live updates in place so engineers can follow a row or chart without losing focus. Respect reduced-motion preferences.
- Share typography, spacing, colors and chart styles across workspace modes and detached panels.

## Home dashboard (Q57)

Open Overview as the unified home dashboard. Keep Quick, Standard and Deep controls prominent. Provide customizable widgets for live local connectivity, adapters, gateway and DNS status, the latest diagnostic results, overall health and affected services, historical trends, recurring problems and unresolved incidents.

Proposed presentation — label live local observations separately from the last saved run. Show the probe, interface and observation time for each summary. On first launch, show available local information and a clear way to start a check. Mark missing history as unavailable. Opening the dashboard alone does not start a full diagnostic run.

## Overall network health (Q58)

Show Healthy, Degraded, Critical or Offline with color and a text label when supported by evidence. Include separate indicators for DNS, latency, packet loss, routing and application performance. Show counts and percentages for healthy, degraded, failed and inconclusive destinations, trends against previous runs and historical baselines, and a plain-language explanation of the main contributors. Identify the probe, measurement window and scope. Withhold a 0–100 health score until the scoring method has been justified and validated.

## Application breakdown (Q59)

Show the overall application status and affected functions. Expand each function to inspect healthy, degraded, failed and inconclusive endpoints, their importance and supporting measurements. Explain how the application rule produced the verdict and identify gaps in test coverage.

## Endpoint catalog (Q60)

Show origin and verification state separately. Let engineers add and edit endpoints, inspect discovery evidence and review address and CDN changes alongside performance history. Identify local customizations when previewing curated updates.

## Endpoint review (Q61)

Show Verified, Probable, Unverified and Obsolete labels, evidence sources, discovery frequency and last seen time. Flag inactive entries for review. Let engineers approve or reject candidates and explain which entries count toward the application verdict.

## Conflicting results (Q62)

Show the service verdict alongside the separate protocol results. Explain which observation determined the verdict, what remains uncertain and what confirmation checks found. Keep all conflicting measurements accessible in the evidence panel.

## HTTP evidence (Q64)

Show reachability, resource access and expected application behavior separately. Display the observed and expected status codes, redirect chain, relevant header evidence and any unresolved explanation. Allow engineers to configure expected responses per application endpoint.

## TLS evidence (Q65)

Show handshake timing, TLS version, cipher suite, certificate subject, issuer, validity period, hostname match and system trust result. Separate approaching expiry from expired certificates. Let engineers configure warning lead times and inspect the evidence behind issuer-change notices.

## Baseline review (Q68)

In History show the active scope, comparable runs, excluded samples, seasonal range, fixed fallback reason and recent trend against a stable reference. Offer freeze, resume and reset for the selected scope. Preview affected metrics before resetting and explain that historical evidence will remain.

## Version 1.2 overview

Run check appears above monitoring. Open Check details for RIPEstat and the mode description. The timeline in each site row shows the latest measured HTTPS response per minute for 30 minutes. All sites share one vertical scale. Gaps indicate missing timings. Select a site for trend and incident details. The median covers 24 hours and is omitted on narrow displays.
