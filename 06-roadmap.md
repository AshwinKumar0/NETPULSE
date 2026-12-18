# Proposed development roadmap

Accuracy and reliability take priority. These phases are proposals, not delivery commitments. Run regression tests at every phase.

| Phase | Deliverable | Exit criteria |
|---|---|---|
| 0 • Feasibility | Python measurement prototype, local FastAPI backend and embedded React window | Launch installed and portable builds offline on a clean machine without separately installed Python or Node.js. Demonstrate cancellation, evidence capture and explicit handling of unsupported protocols. |
| 1 • First usable check | P01–P06 subset, P07 and P08 basics | An engineer can check one hostname, inspect local context, DNS, available address families, ping and HTTPS timings, save and reopen a run, and export JSON. Healthy downstream traffic prevents a false intermediate-hop verdict. |
| 2 • Diagnostic depth | P02–P06 | Verify mode budgets, delivery endpoints, references, resolver comparisons, path attribution, throughput limits and supported advanced protocols against controlled cases. |
| 3 • History and operations | P02, P07, P09, P10 | Verify baseline matching, retention, schedule cancellation on exit, alert deduplication and recovery, settings rollback and target imports. |
| 4 • Reporting and distribution | P01, P03, P08 | Verify all six views, audience-specific exports, redaction, installer upgrades and portable operation on clean machines. |
| 5 • Pilot | All local requirements | Review incorrect conclusions with NOC engineers, calibrate thresholds, document limitations and verify management summaries against source evidence. |

## Future extensions

Evaluate optional AI, central synchronization, web dashboards and router integration separately after local behavior is reliable. Preserve offline operation.

## Open decisions

First release scope, supported Windows versions, reference endpoints, transfer budgets, retention defaults and pilot success thresholds. Record decisions in the [project log](DECISIONS.md) as they are made.

## Proposed placement for P11 (Q43)

Phase 3 adds searchable incidents and feedback. Phase 5 validates recurring patterns, similar-case suggestions, accuracy reporting and human approval of proposed changes.

## Proposed placement for P12 (Q44)

Phase 1 verifies offline startup and usable local checks with an empty cache. Phase 2 adds timestamped DNS and route history, local ownership data, offline guidance and manual imports. Phase 3 adds reconnection refresh and interrupted-update recovery.

## Confirmed first milestone (Q50)

Phase 1 delivers a working Windows application with real network tests, a basic dashboard, local SQLite history and report generation. Phase 0 is preparation within that milestone. A prototype with simulated data alone does not complete it.

The proposed first workflow is a manual check of one hostname with local context, DNS, reachability and HTTPS timing. Display the evidence, persist it in SQLite, reopen it after restart and export JSON. The initial test list and export format remain proposals.

After the first milestone, expand advanced diagnostics and intelligence, then historical analysis and automation, followed by commercial packaging. The detailed phase assignments above remain provisional.

## Responsive workspace plan (Q55)

Proposed sequence — validate mixed-scale multi-window behavior during host selection. Build responsive layout foundations into the first dashboard. Complete the four modes and detachable workspaces before desktop release. Deliver tablet and mobile browser layouts with the future web dashboard.

## Recommended sequence and defaults (Q68)

Follow Q51 in order: review requirements, research measurement methods, finalize architecture and data contracts, review an interactive dashboard, then implement the working application. Record findings between stages. Prototype pywebview first with Qt WebEngine through PySide6 as fallback. Retain Python, FastAPI, React, TypeScript and SQLite. Start with the one-host workflow and JSON export. Capture baseline context from the first run. Activate adaptive thresholds only after Phase 3 testing and pilot validation.
