# Historical planning and decisions

See [current status](PROJECT-PLAN.md). Older builds mentioned below are historical.

## Decision log

- 2026-12-16 — Initial baseline from discovery questions 1–40. The later decision to use a separate directory supersedes deletion. The existing Python project remains untouched. No source code or settings were migrated.
- 2026-12-16 — Q41 approved evidence-based, version-controlled thresholds with periodic review (P06). See the methodology and quality strategy. Numeric limits remain undecided.
- 2026-12-16 — Q42 confirmed qualitative confidence per suspected cause, with evidence explanations and follow-up tests. Numerical scores require real-world statistical validation (P06).
- 2026-12-16 — Q43 approved incident history, engineer feedback, accuracy reporting and human review of proposed rule changes (P11).
- 2026-12-16 — Q44 approved offline diagnostics, timestamped caches, online refresh and manual database imports (P12).
- 2026-12-16 — Q45 approved automatic interface selection by default, manual overrides, saved preferences and change detection (P13).
- 2026-12-16 — Q46 approved standard-user operation with explained, test-specific elevation and continued checks after denial (P14).
- 2026-12-16 — Q47 approved separate application and diagnostic logs, a troubleshooting console and redacted support bundles (P15).
- 2026-12-16 — Q48 approved automatic update checks, user-approved installation, offline packages, verification, backup and rollback. Stable is the default channel (P16).
- 2026-12-16 — Q49 selected A only. Store diagnostic data locally by default (P07). Other privacy options remain undecided.
- 2026-12-16 — Q50 approved a working end-to-end application as the first milestone, followed by phased expansion. See the roadmap for acceptance criteria.
- 2026-12-16 — Q52 supersedes the Q36 backend choice. Use Python for its library ecosystem, community support and access to emerging technologies. Retain React, TypeScript and SQLite. The desktop host and packaging tool remain open.
- 2026-12-16 — Q53 confirmed FastAPI and an embedded React desktop window. Preserve the option of a future centralized web deployment. The window framework and packaging tool remain open.
- 2026-12-16 — Q54 [Desktop framework evaluation](08-desktop-evaluation.md) recommends prototyping pywebview first. Final selection remains open.
- 2026-12-16 — Q55 approved adaptive layouts, four workspace modes, detachable panels and future tablet and mobile web support (P17). Desktop framework selection remains open.
- 2026-12-16 — Q56 approved a custom NetPulse design system combining dense monitoring views, clean typography, subtle motion and live network visualization (P08, P17).
- 2026-12-16 — Q57 selected the unified home dashboard on launch, with customizable widgets and prominent diagnostic controls (P08, P17).
- 2026-12-16 — Q58 approved descriptive health indicators, destination percentages, trends and plain-language explanations. Defer a numerical health score until validated.
- 2026-12-16 — Q59 approved application-specific evaluation by endpoint importance and affected functionality, distinguishing partial degradation from outages (P03, P06, P08).
- 2026-12-16 — Q60 approved curated, manual and dynamically discovered endpoints, verification labels and CDN assignment history (P03, P04, P06).
- 2026-12-16 — Q61 approved automatic endpoint verification using independent evidence, engineer review and exclusion of unverified candidates from application verdicts (P03, P06).
- 2026-12-16 — Q62 approved application-specific handling of conflicting protocol results, confirmation tests and evidence preservation (P04, P06, P15).
- 2026-12-16 — Q63 approved phase-by-phase timing analysis, comparisons and confidence-based differentiation of network, server and CDN issues (P04, P06).
- 2026-12-16 — Q64 approved separate HTTP reachability, access and expected behavior assessments using application-specific response rules (P03, P04, P06).
- 2026-12-16 — Q65 approved TLS timing, system trust validation, certificate and issuer analysis, configurable expiry warnings and retained evidence (P04, P06, P15).
- 2026-12-16 — Q66 approved bounded retries and automatic investigation of apparent unreachability across DNS, addresses, protocols, paths, references and history (P02, P04, P06).
- 2026-12-16 — Q67 approved diverse, configurable reference groups, historical reliability selection and exclusion of unhealthy references from baseline calculations while retaining evidence (P03, P06, P07).
- 2026-12-16 — Q68 approved adaptive baselines with fixed fallback. Apply recommended defaults for unresolved choices while retaining explicit decisions. Q51 review sequence adopted. Q54 selects pywebview for prototyping and PySide6 with Qt WebEngine as fallback. See the [requirements review](09-requirements-review.md).
- 2026-12-16 — [First-milestone measurement standards](10-measurement-standards.md) records source-backed interpretation rules and acceptance examples. Performance cutoffs await validation.
- 2026-12-16 — First milestone contract and SQLite v1 schema defined. Six database tests passed on SQLite 3.49.1.
- 2026-12-16 — Q69 selected Python first. Keep measurement adapters replaceable and consider Rust only for measured bottlenecks. No Rust dependency in the first milestone.
- Interactive prototype — Open NetPulse (archived) or read the [walkthrough](prototype/README.md). All observations are simulated.


- 2026-12-16 — v0.2 adds per-resolver A and AAAA, ICMP statistics, offline ASN and Windows trace evidence. Previous v0.1 ZIP (archived) remains available.

- 2026-12-16 — v0.3 introduces optional reference checks, bounded confirmation, evidence links and descriptive timing baselines. Previous v0.2 ZIP (archived) remains available.

- 2026-12-16 — v0.4.0 makes the default target editable and Run check actionable on first launch. It explains missing input and checks packaged button behavior.

- 2026-12-16 — v0.5.0 adds automatic PC, gateway and adapter diagnostics to separate local evidence from website results (P04, P06, P13). Automatic route changes limit historical comparisons. See previous v0.4.0 ZIP (archived).

- 2026-12-17 — v0.6.0 adds automatic DNS record comparisons, conditional encrypted DNS and certificate checks with renewal warnings (P04, P06, Q65).

- 2026-12-17 — v0.7.0 adds Deep reference pings, paired route bars, hop history and support guidance (P04, P06, P08). Previous ZIP (archived).

- 2026-12-17 — v0.8.0 adds bounded Deep speed checks, loaded latency and stability summaries (P04, P06, P08). Previous ZIP (archived).

- 2026-12-17 — v0.9.0 adds automatic monitoring, performance history and confirmed alerts (P02, P07, P09). Previous ZIP (archived).

- 2026-12-17 — v1.0.0 adds multi-site monitoring, a scoped health score, incident timelines, native notifications and rolling management reports (P02, P08, P09). Previous ZIP (archived).

- 2026-12-17 — v1.1.0 adds automatic incident investigation, evidence-based recommendations and seven-day recurrence counts (P04, P08, P09). Previous ZIP (archived).

- 2026-12-17 — v1.2.0 adds a responsive network overview and aligned 30-minute HTTPS traces (P08, Q56). Previous ZIP (archived).
