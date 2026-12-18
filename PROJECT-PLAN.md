# NETPULSE • Original plan and delivery ledger

**Baseline** 1.5.2, installer revision 3. The original plan remains in [01-product](01-product.md), [06-roadmap](06-roadmap.md) and [the decision log](DECISIONS.md). This ledger interprets the available implementation and tests. It does not change the approved requirements.

| Scope | Worked on | Delivered at stated scope | More work | Pending |
|---|---:|---:|---:|---:|
| Six phases | 5 | 1 core milestone | 4 | 1 |
| Seventeen complete requirement definitions | 15 | 0 fully accepted | 15 | 2 |

“Worked on” includes both delivered and partially covered rows. Pending means no substantial implementation of that specific workflow was confirmed. An acceptance gap can mean missing verification or missing functionality. Nothing here implies management sign-off. **The one-host workflow works** even though the wider product requirements remain open.

## Six phases

| Phase | Original intent | Evidence today | Exit work |
|---|---|---|---|
| 0 · More work | Windows feasibility and local engine | Python, FastAPI, React, WebView2, SQLite, portable startup, installer and offline self-test on development PC | Launch both formats on clean Windows 10/11 standard accounts. Test missing runtime, scaling, cancellation and unsupported protocols on real hosts in an authorized lab. |
| 1 · Core delivered | One host from input to evidence | Quick check, DNS, IPv4/6, ping, HTTPS, named result, SQLite history, reopen and JSON. Native synthetic walkthrough and previous saved-report review. | Preserve these checks in every change. Repeat empty-cache outage and clean-host acceptance alongside Phase 0. |
| 2 · More work | Explain where a failure occurs | Three modes, DNS evidence, HTTPS retries, TLS, references, routes, ASN and location estimates, throughput limits | Test delivery endpoints, resolver conflict, IPv6 fallback, shared traffic limits and ambiguous ownership against controlled truth. Document unsupported protocols. |
| 3 · More work | Keep a shift history and act on incidents | Monitoring, baselines, events, pause, recovery, recurrence, saved evidence and desktop notifications | Finish retention, settings recovery, scheduled budgets, target import, configurable alert delivery and incident feedback. |
| 4 · More work | Reports and safe distribution | Native JSON, ISP text and management HTML, portable and setup builds. Isolated upgrade test retained a synthetic database. | Finish audience-specific exports and redaction, dependency review, publisher signing, clean-machine upgrade and rollback, DPI and unattended failure cases. |
| 5 · Pending | NOC pilot | Local scenarios and development evidence only | Owner selects authorized operators, approved targets and success criteria. Record confirmed causes, disagreements, time to evidence and false alarms. Compare management totals with raw runs. |

Phase numbering follows the original plan. Phase 0 was preparation inside the first milestone. Later work started before earlier acceptance checks closed.

## Requirement ledger

Each row gives the strongest confirmed starting point and an acceptance task. Refer to [product requirements](01-product.md) for the full scope and [quality scenarios](07-quality.md) before declaring completion.

| ID | Current evidence | What the next contributor should demonstrate |
|---|---|---|
| P01 · Partial | Per-user setup, ZIP, WebView2 preflight, file lock check | Clean install, repair and upgrade on both supported Windows candidates. Preserve settings and data. |
| P02 · Partial | Quick, Standard, Deep, watch loop, pause and manual preemption | Bound scheduled checks and concurrency. Confirm all work ends on exit under load. |
| P03 · Partial | Manual hosts, pinned sites and reference pair | Add service groups, delivery endpoints, per-target overrides and Excel/CSV/YAML round trips that preserve overrides. |
| P04 · Partial | Local context, DNS, web, ping, path and speed evidence | Measure transfer ceilings, off-peak scheduling and competing traffic. Test the difference between an unavailable and a failed probe. |
| P05 · Partial | Active-path estimates and ASN mapping | Validate against known multi-upstream routes. Show uncertainty for missing hops and changes. Forced routing remains outside this release. |
| P06 · Partial | Rules, findings and saved historical comparisons | Document contrary evidence and threshold versions. Calibrate against approved cases before enabling adaptive decisions. Optional AI remains deferred. |
| P07 · Partial | Local SQLite and saved checks | Specify retention, preview affected rows and test restore. Keep expiry disabled until an owner approves a policy. |
| P08 · Partial | JSON, ISP TXT, management HTML and comparisons | Test branded PDF/Excel, audience-specific fields, private IPv4/6, DNS names, credentials, snippets and user review before export. |
| P09 · Partial | Dashboard alerts, Windows notifications, suppression and recovery | Test severity mapping, opt-in email and messaging integrations using fake transports. No outbound messages in tests. |
| P10 · Partial | Preferences, targets and defaults | Validate profile import, bad settings, recovery, rollback and factory reset without touching real profiles. |
| P11 · Partial | Incident timeline, recurrence and related checks | Link engineer-confirmed causes and resolutions. Evaluate similar cases and rule accuracy with human approval. |
| P12 · Partial | Local history, bundled lookup data and online refresh paths | Verify an empty cache, stale labels, interrupted refresh, restricted-network import and recovery. |
| P13 · Partial | Active route and adapter observations | Validate adapter selection, source binding, VPN conflicts and saved profiles across network changes. |
| P14 · Partial | Standard-user installation and capability evidence | Test denied elevation and restricted checks. Continue all permitted steps with clear reasons. |
| P15 · Pending | Report exports exist. Separate support logging workflow unconfirmed. | Implement bounded rotating logs, severity controls, support console and a redacted bundle with a preview. |
| P16 · Pending | Manual setup upgrade exists. Application updater unconfirmed. | Design signed manifests, explicit approval, Stable/Beta, offline packages, backup and rollback. Reject tampering and interrupted installs. |
| P17 · Partial | Two themes, responsive panes, map controls, 50 view IDs exercised at two widths | Test mixed DPI, four workspace modes and detachable multi-monitor panels. Verify keyboard focus and restore after unplugging a monitor. |

## Next three independent branches

1. **codex/p08-export-privacy** — add adversarial synthetic export tests first. Produce a field-by-field disclosure matrix. Keep full engineering evidence available locally.
2. **codex/p01-clean-install** — record VM version, runtime state, DPI, upgrade source, expected result and actual result for each setup case. Never substitute the user's installed copy.
3. **codex/p07-retention-review** — write a read-only inventory and a restore test. No automatic expiry or destructive migration.

Keep router integration, central synchronization, mobile web and optional AI separate until the local workflow is reliable. Use one branch per task. Before changing a status record the commit, scenario, result, reviewer and outstanding limitations in the pull request.

## Reading guide

| Question | Read in order |
|---|---|
| What was agreed and why? | [Product](01-product.md) → [decisions](DECISIONS.md) → [requirements review](09-requirements-review.md) |
| What is the minimum release? | [First milestone](11-first-milestone.md) → [roadmap](06-roadmap.md) → [handoff](RELEASE-HANDOFF.md) |
| What should a check mean? | [Diagnostics](03-diagnostics.md) → [measurement standards](10-measurement-standards.md) → [quality](07-quality.md) |
| Where does the evidence go? | [Architecture](02-architecture.md) → [data](04-data.md) → [desktop evaluation](08-desktop-evaluation.md) |
| How should the interface behave? | [Design instructions](AGENTS.md) → [interface](05-interface.md) → [navigation](design/navigation.md) |
| How do I work safely? | [Contributing](CONTRIBUTING.md) → [verification](VERIFICATION.md) → [engineering history](DEVELOPMENT.md) |
