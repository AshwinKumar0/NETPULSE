# NETPULSE 1.5.3 UI review

Baseline tag `v1.5.3` at `e72beae`. Scope is the 11 findings and nine proposals from the 1.5.2 review. Reviewers used the 1.5.3 sources with synthetic data. No customer reports or external probes were used. Baseline screenshots are from the tag build, not an installed copy. The desktop tests ran the Windows WebView from source.

## Findings and regression checks

| # | Reproduce | Evidence and change |
|---|---|---|
| 1 | Pause monitoring and select a site with no 30-minute timings at 1024 × 576 | The 0 ms tick touched the first time label. Text sat over an empty plot. The exact Max collision was not reproduced. Empty charts now show a message and any baseline separately. With data, statistics, ticks and readout occupy separate rows. Tested tick separation. |
| 2 | Settings → Notifications | Two Alert history buttons became one. Tested that it opens Alert history. |
| 3 | Route or Geography → address and path | Two identical Recorded fields labels obscured separate JSON objects. Both now have specific names. Both objects parsed successfully in the fixture. |
| 4 | Reports → Overview → coverage | A synthetic 974.2349999999999 ms median now reads 974.23 ms. Display formatting is separate from stored and exported measurements. |
| 5 | Connectivity → IP families | Selected HTTPS rows previously showed ping advice. Tested HTTP 503 and 200. Missing families use recorded DNS answers where possible, otherwise availability stays unknown. Tested missing IPv6 after an IPv4-only answer. |
| 6 | Connectivity → Ping | Added address, units, scale, legend and readout for focused or hovered attempts. Tab moved from a timeout to a 12 ms reply. Tables retain per-attempt evidence. |
| 7 | Find → dns | Five groups became one matching group with two links. |
| 8 | Settings → About | Availability and build dates are distinct. Refresh capabilities reloads local capability and check list information. It does not update DB-IP. Verified the capabilities request. |
| 9 | Reports → Recent checks | Diagnostics overview replaces Open. Tested both the result and All saved checks destinations. |
| 10 | Save JSON | Suggested filename now includes a sanitized host, UTC start, mode and short run identifier. Hostnames in filenames may be sensitive. Rename before external sharing. Tested native Save As, cancellation, JSON parsing, support text and management HTML. |
| 11 | Short dashboard | Enlarged small chart labels and made room for request metrics. Short reports use outer scrolling. Intentional scrolling remains for the map and long evidence. |

## Consolidation decisions

- Route and Geography cross-link the selected path. Both views remain for hop inspection and spatial analysis.
- Timeline already has the selected investigation and chart. Investigation retains its full episode table. Both reuse the episode selection and details. No tab removal without validation.
- Recent checks remains a five-row preview. Saved checks owns filtering and full history.
- Overview and Performance reuse the existing time and site controls. A direct link opens Performance.
- Records groups matching successful DNS responses with the same method, hostname, type, response code, aliases and answers. Expand through selection for individual TTL, timing and raw data. Turn grouping off to inspect all rows. Failed checks stay separate. Resolvers is unchanged.
- Comparison keeps eligibility and deltas. Added source links to the shared inspector. No changes to comparison calculations.
- Full evidence remains a diagnostic report with all sections. Existing shortcuts and detail screens remain.
- Exports owns format selection. Contextual export buttons remain. The ISP report links to exports and hop details.
- The ISP report keeps destination and assessment context. Route remains the home for investigation.

## Reproduction

Use the Windows setup in CONTRIBUTING.md. Run `python tools/demo.py`, then `npm run live`, `node workflow.cjs` and `node ui-audit.cjs after` from prototype (demo runs at repository root). The latter uses synthetic fixtures only. Review the ignored screenshots and control inventories under design/shift-workflow/after. For native checks use `python tests/workflow_smoke.py` and `python tests/incident_smoke.py` from the root in an isolated desktop session. Run `python -m pytest -q tests` for backend regressions.

All 184 tests passed. Chrome exercised 50 views × 2 themes × 3 CSS viewport sizes (720 × 768, 1024 × 576, 1672 × 941) before and after. Separate captures cover search and populated charts. The checks cover navigation geometry, selected container overflow, targeted interactions and browser exceptions. Visual review was sampled. Synthetic data exercised the route disclosures, DNS grouping, dual-family and missing-family states. The full matrix does not exercise every combination of records, settings and dialogs. Native dialogs were tested on the development machine only. Screen readers, real mixed-DPI monitors and clean-machine installation remain unverified. No diagnostic logic, schema or data migration changed.
