# Quality and acceptance strategy

Test deterministic analysis with recorded or synthetic observations before relying on live networks. Separate measurement failures from application failures. See [release evidence](RELEASE-HANDOFF.md) for completed checks.

| Scenario | Expected behavior |
|---|---|
| Intermediate hop loses 80% of replies, destination healthy | Preserve the hop result without declaring forwarding loss. |
| DNS answers differ across resolvers, all endpoints healthy | Show mapping differences without declaring a DNS fault. |
| IPv6 configured but failing, IPv4 healthy | Distinguish families and report fallback delay only when measured. |
| High local load and slow gateway | Flag measurement interference and avoid confident upstream attribution. |
| Slow delivery endpoint, healthy homepage | Identify the affected endpoint without claiming measured playback buffering. |
| Missing hops and conflicting ASN evidence | Show uncertain provider identity and retain conflicting evidence. |
| Sparse samples or no history | Suppress unsupported percentiles and mark unavailable baseline comparisons. |
| Concurrent automatic transfers | Respect the shared budget and record skipped tests. |
| Repeated failure, cancelled run, then recovery | Deduplicate alerts and exclude cancellation from recovery decisions. |
| Exit during a run | Stop scheduled work and children, retain partial observations and reopen safely. |
| Open run B after run A | Display and export only B’s evidence. |
| External report with seeded sensitive fields | Ensure configured private identifiers are absent from text, metadata and embedded data. |
| Invalid profile import or failed migration | Preserve the last valid configuration and recover readable history. |
| Retention cutoff during active collection | Remove only eligible finalized runs and their dependent records. |

## Verification layers

1. Unit tests cover parsing, units, statistical boundaries, thresholds and contradictory evidence. Replay identical snapshots to verify reproducibility.
2. Integration tests use controlled DNS and HTTP fixtures, simulated routes, disposable SQLite databases and mock notification sinks.
3. Desktop tests cover first launch, keyboard use, both themes, cancellation, report switching and offline operation. Test installer and portable builds separately.
4. Pilot checks compare findings with independently verified incidents. Record environment, expected behavior, actual conclusion and reviewer assessment. Add a regression case for each false diagnosis.

Before release, record build ID, rule version, environment, passed and failed scenarios, outstanding limitations and evidence links. Block release on data loss, unredacted test identifiers or reproducible false provider attribution.

## Threshold release check (Q41)

For each added or changed threshold, verify the source and its applicability, rationale, limitations, version, validation evidence and review date. Test values below, at and above the boundary plus insufficient samples. Replay representative healthy and degraded ISP cases and document changed verdicts before release.

## Confidence acceptance check (Q42)

Replay a confirmed service slowdown with ambiguous path evidence. Confirm that the slowdown remains visible without a high-confidence provider attribution. Remove supporting measurements or introduce conflicting observations and verify confidence falls where warranted. Check the ranking, evidence explanation and suggested discriminating test. Verify no numerical confidence appears before real-world statistical validation.

## Incident learning checks (Q43)

Link two runs to one resolved incident. Verify search, recurrence counts and links to the resolution. Review one finding as partially correct and leave another unreviewed. Expect one partial verdict, one of two reviewed and no change to original findings. Confirm pending and rejected proposals cannot alter active rules. Verify an approved and tested revision applies only to new analyses.

## Offline acceptance checks (Q44)

Start disconnected with an empty cache and verify local checks remain usable. Repeat with earlier healthy DNS and path observations. Confirm live failures remain visible, historical values show timestamps and no false recovery occurs. Test a valid offline import, a corrupted update and closing during refresh. Verify the last valid snapshot survives failure, no updater remains after exit and reconnection while open triggers refresh without altering completed findings or active diagnostic rules.

## Interface selection checks (Q45)

Verify automatic selection with Ethernet, Wi-Fi, a VPN and competing default routes. Test explicit adapter and source selection for each supported family. Switch adapters mid-run and verify affected samples are flagged. Reopen a saved profile on a laptop without the selected adapter and verify the missing selection is visible before collection. Verify unsupported tests cannot claim to have used a requested source.

## Privilege checks (Q46)

Launch as a standard user and run ordinary tests without prompts. Decline elevation during a mixed run. Verify the restricted test is recorded as skipped, never as network failure, and other checks finish. Grant elevation in a separate run and verify only the selected operation is elevated and the helper exits.

## Logging and support checks (Q47)

Verify stream separation and all four log levels. Force rotation and verify older logs decompress correctly and raw measurements remain available even at Error level. Filter the console by run and export a bundle. Inspect every archive entry, filename and metadata field for seeded sensitive values. Check that unrelated runs are excluded, local originals remain intact and a simulated redaction failure leaves no export.

## Software update checks (Q48)

Exercise installed and portable builds with online and offline packages. Verify Stable is the default, Beta requires opt-in, and declining installation leaves files and data untouched. Reject tampered or untrusted packages. Simulate backup failure and confirm installation stops. Interrupt an upgrade after database migration and verify the previous version can reopen the restored history, settings, profiles and customizations. Check the same records after a successful upgrade.

## Local storage default (Q49)

On a fresh installation and a fresh portable copy, run a controlled diagnostic with default settings. Verify the evidence and results are available locally after a restart without connectivity. Verify no diagnostic records are uploaded to central storage. Distinguish diagnostic requests to test targets from synchronization traffic.

## First milestone acceptance (Q50)

Run a real check from the Windows dashboard against a controlled hostname. Compare the displayed target, timestamps, observations and verdict with the saved SQLite record. Restart offline, reopen the same run and generate a report from stored evidence. Verify the report matches the original run without repeating the check. Repeat with a known failure and confirm that failed and unavailable measurements remain distinguishable.

## Desktop lifecycle (Q53)

Launch offline without opening an external browser. Verify the bundled React dashboard can read saved runs through local FastAPI. Check that other machines and unrelated browser sessions cannot issue diagnostic commands. Close the window during a test and verify the scheduler, child processes and local server stop. Relaunch and verify the partial run remains available.

## Responsive workspace checks (Q55)

Proposed desktop matrix covers 1280×720, 1366×768, 1920×1080, 2560×1440, 3440×1440 and 3840×2160. Exercise supported Windows scaling settings from 100% through 200% and resize the window during a run. Check all four modes for usable controls, readable charts, accessible evidence and preserved filters. Confine horizontal scrolling to wide tables where needed.

Detach a panel, move it between monitors with different scaling, disconnect a monitor and reopen the app on a laptop. Verify all panels remain reachable, results stay synchronized and no duplicate checks start. Test keyboard docking, layout reset and full-screen exit. Test touch and rotation separately when the web dashboard ships.

## Visual design checks (Q56)

Review dense results and live network paths in both themes and all four workspace modes. Verify status meaning remains clear without color, chart units and timestamps are legible, missing samples differ from zero and incoming measurements preserve focus and selection. Check reduced-motion behavior.

## Startup dashboard checks (Q57)

Verify the unified Overview opens on first launch, after a saved run and while offline. Confirm the three diagnostic modes are easy to reach. Check that empty history is never shown as a healthy result and that a previous healthy run cannot mask a current local outage. Rearrange widgets and verify the saved layout survives restart.

## Overall health checks (Q58)

Exercise healthy, degraded, critical, offline and insufficient-evidence scenarios. Verify that missing evidence alone cannot produce Healthy or Offline. For a mixed run, reconcile category counts and percentages with the reported denominator. Verify explanations match observations, missing baselines are identified and no unvalidated composite score appears.

## Multi-endpoint application checks (Q59)

Replay a YouTube scenario with a healthy homepage and repeated slow responses from some video delivery endpoints. Verify partial degradation is attributed to tested content delivery, healthy endpoints remain visible and the report does not claim a complete outage or confirmed playback buffering. Contrast with a fixture where all required functions fail and one with insufficient coverage. Verify that an optional endpoint failure alone cannot trigger a complete outage.

## Endpoint lifecycle checks (Q60)

Replay an application response containing a previously unseen delivery hostname. Verify it appears as a candidate distinct from verified endpoints. Rotate addresses within the same CDN and check for false provider changes. Replay a CDN change with and without performance degradation and check that the explanation distinguishes association from cause. Refresh the curated catalog and verify manual entries, local edits, disabled targets and historical results survive.

## Endpoint verification checks (Q61)

Repeat a single-source observation and verify frequency increases without independent corroboration. Supply independent evidence meeting the application rule and verify promotion. A failing unverified candidate must remain visible without changing the application verdict. Exercise manual approval and rejection, flag inactive records, and verify later decisions do not rewrite historical results.

## Conflicting protocol checks (Q62)

Replay successful HTTPS and zero ICMP replies for the same address and time window. Verify the request is shown as successful, the ICMP result remains visible and no outage or confirmed firewall diagnosis is inferred. Reverse the fixture to verify a successful ping cannot override repeated HTTPS failures. Check bounded confirmation attempts, reduced confidence for unresolved causes and preservation of all observations.

## Network versus server checks (Q63)

Replay slow first-byte timing with normal connection timings and no independent server evidence. Confirm the delay is visible without assigning a definite server fault. Contrast a single slow CDN address with simultaneous degradation across unrelated destinations. Verify comparisons identify scope, explain uncertainty and recommend confirmation tests. Include redirects and reused connections to check for double-counted timings and absent phases incorrectly reported as zero.

## HTTP response checks (Q64)

With successful DNS, TCP and TLS, replay a 403. Verify the responder is reachable, access was refused and no network outage or specific blocking reason is inferred. Test an expected login redirect and an unexpected redirect to a different destination. Check that a 429 with Retry-After displays rate-limit evidence and that a 503 remains distinct from a connection timeout. Verify a profile expecting 401 can pass its challenge check without claiming access to protected content.

## TLS acceptance checks (Q65)

Use controlled fixtures for a valid chain, a Windows-trusted private issuer, an untrusted chain, hostname mismatch, expired and not-yet-valid certificates. Check warning boundaries using a fixed clock. Compare TCP timeout, negotiation failure and certificate rejection. Verify negotiated details are preserved when available. Confirm a legitimate issuer rotation alone never produces a confirmed interception finding.

## Unreachability checks (Q66)

Replay DNS failure, one failed address with a working alternative, IPv6 failure with IPv4 success, silent intermediate hops, isolated destination failure and widespread failure. Verify the result distinguishes untested phases from failed attempts and uses available references and prior successes. Confirm retry limits, timeouts, cancellation and forced-family settings remain effective during automatic investigation.

## Reference selection checks (Q67)

Use fixtures with domestic and international targets, multiple ASNs, shared providers, different reliability histories and custom groups. Verify shared dependencies are identified and unsuitable references do not enter the healthy baseline. Confirm excluded failures remain visible and widespread reference failures cannot produce a misleading healthy comparison.

## Baseline checks (Q68)

Exercise sparse history, weekday and weekend peaks, time zone changes, mismatched interfaces, connection types and address families. Verify no current or future sample influences its own evaluation. For the illustrative series 10, 11, 12, 13, 14 ms, expect median 12 and MAD 1 ms. Exercise zero MAD separately. Exclude a confirmed outage from training while preserving it on the timeline. Replay slow degradation and verify a rolling baseline cannot hide it. Freeze, resume and reset one scope and verify other scopes and previous verdicts remain unchanged. Test fixed fallback after retention removes eligible history.

## Optional Rust replacement criteria (Q69)

Profile the packaged Python build first. If a specific adapter limits performance, replay the same controlled cases against both implementations. Compare outcomes, missing values, units, timing tolerances, errors, cancellation and cleanup. Measure CPU, peak memory, timing variance and throughput at equal concurrency and timeouts. Verify offline packaging and Python fallback. Adopt a replacement only if the measured improvement justifies its distribution and maintenance costs without reducing diagnostic accuracy.

## Local connection acceptance · v0.5.0

tests/test_local.py covers IPv4 and scoped IPv6 address layout, combined route metrics, tied routes, counter resets, DNS failure, tool errors, silent gateways, route-change exclusion in both directions, duplicate gateway suppression, ISP text privacy and earlier reports. The desktop smoke test expands saved adapter details, reads the exported JSON and checks the ISP text. The packaged live test requires saved local observations. Physical interface failover, simultaneous active VPNs and real IPv6 gateway checks still need field testing.


Version 0.6.0 adds tests/test_identity.py for DNS aliases, cache lifetime, negative responses, configured resolver limits, encrypted timeouts, chain metadata, rejection, validity boundaries and issuer changes. Use tests/desktop_smoke.py deep --compare for live desktop verification.

## Windows preview 0.7.0

Run tests/test_path_health.py for silent hops, delay recovery, persistent rises, reference jitter, history, adapter mismatch and escalation. Run tests/desktop_smoke.py deep --compare to verify automatic reference selection, the interactive hop chart, two live runs and both exports. A different IP or a connection change can legitimately prevent baseline matching.

## Windows preview 0.8.0

Run tests/test_speed.py to verify generated upload data, fixed endpoints, budgets, no transfer in Quick or Standard, private-address rejection, missing metrics and cancellation. Use tests/desktop_smoke.py deep --compare to check display, replay and support export with a disposable database. Two runs can consume 24 MiB of speed-test payload plus overhead.

## Windows preview 0.9.0

tests/test_watch.py covers isolated monitoring storage, scoped baselines, missing readings, repeated alert suppression, recovery, pause persistence, cancellation and session protections. Run tests/desktop_smoke.py quick to verify graph rendering, range changes and pause/resume in the embedded desktop.

## Windows preview 1.0.0

Run tests/test_noc.py for score thresholds, weighting, coverage gaps, independent failures, notification deduplication, report escaping and concurrency bounds. The packaged self-test creates an invisible Windows notification icon, sets its fields on the UI thread, and disposes it. No test banner is shown. The desktop smoke test checks both the automatically generated HTML and the saved report.

## Windows preview 1.1.0

tests/test_investigation.py covers same-address and cross-adapter exclusion, gateway deduplication, phase evidence, category guidance, recurrence and expiry. Run tests/incident_smoke.py for a disposable offline Windows dashboard and HTML report with two simulated DNS incidents. It uses no real incident data.
