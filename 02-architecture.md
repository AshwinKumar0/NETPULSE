# NetPulse architecture

See the [first milestone contract](11-first-milestone.md) for implementation scope and the SQLite schema.

Confirmed stack — Python for application logic and network diagnostics, React and TypeScript for the dashboard, and SQLite for local storage. Q53 confirms a local FastAPI backend and an embedded Windows desktop window for React. Prototype pywebview first and retain PySide6 with Qt WebEngine as fallback. Validate offline packaging before distribution.

## Components and ownership

| Component | Responsibility |
|---|---|
| Desktop host | Load bundled UI assets, detect runtime capabilities and own application lifetime. |
| React dashboard | Collect typed requests, render progress and display stored findings. Keep diagnostic rules in Python. |
| Application controller | Validate settings, snapshot a run plan, schedule work, enforce budgets and propagate cancellation. |
| Measurement adapters | Return timestamped observations, method, units, endpoint and errors. Isolate OS-specific behavior. |
| Analysis engine | Evaluate immutable observations against versioned rules and historical inputs. Produce evidence-linked findings. |
| Persistence | Apply migrations, store partial runs, query history and enforce retention. |
| Outputs | Produce reports and alert events from the same findings. Redact external output before delivery. |

## Run lifecycle

1. A manual action or in-app schedule requests a run. Resolve the effective profile and detect unavailable capabilities.
2. Create a run ID and persist a settings snapshot without credentials. Record local context before probing targets.
3. Stream progress to the UI and persist observations as they arrive. Reserve time and bandwidth for confirmation tests.
4. Evaluate evidence, persist findings and finalize as complete, partial, cancelled or failed. A completed run can still contain a service failure.
5. Publish the summary and evaluate notification rules. A report export failure must leave the saved evidence readable.

On exit, stop the scheduler, cancel active work and child processes, flush collected evidence and close storage. On restart mark interrupted runs partial. Never silently resume old measurements.

## Boundaries

React calls a versioned local FastAPI interface for commands, progress and results. Keep diagnostics independent of FastAPI so a future centralized deployment can reuse the same engine and API contracts. Desktop-only controls stay local. Proposed desktop lifecycle — the host starts FastAPI on loopback, restricts requests to the application session, then opens the bundled dashboard in an embedded window. Closing the app stops monitoring and the local server. No external browser or central server is required. Keep synchronization, router integrations and AI optional. AI may summarize findings but cannot change stored measurements or override a rule verdict.

## Packaging checks

Bundle Python and its dependencies for both installed and portable builds. Test on clean offline Windows machines without Python or Node.js installed. If a host needs WebView2, also test with that runtime absent and provide an offline deployment option. Keep installed data separate from program binaries. Verify portable storage is writable before collecting. Ask for a location if necessary. Upgrades preserve profiles and history.

## Proposed offline update flow (Q44)

Use the same import path for online refresh and manual files. Stage the candidate, validate its source, integrity, schema and version, then switch the active snapshot atomically. On failure or cancellation retain the last valid snapshot. Pin the reference version used by each run. Check for missed refreshes on next launch. Keep diagnostic rule changes subject to Q43 approval.

## Proposed privilege boundary (Q46)

Keep the dashboard, scheduler and controller at standard privilege. For an operation requiring elevation, use a short-lived helper restricted to the approved test with validated parameters. Return the result and exit. Do not elevate the whole application or retain elevated access for later checks.

## Proposed update sequence (Q48)

Separate release checks from installation. Route online and offline packages through the same signature, integrity, version and build compatibility checks. Require approval for the specific release. Wait for active diagnostics to finish, pause scheduling and verify a recoverable backup before modifying application files or data. Stage the release and validate startup and database access. On failure, restore the previous application and matching data snapshot together. Keep software updates separate from reference database refreshes.

## Python first, optional Rust modules (Q69)

Python owns measurement orchestration, diagnostic rules, storage and FastAPI. Implement the first measurement adapters in Python. Keep their contracts independent of the implementation language. The first release requires no Rust toolchain or separate Rust service.

If profiling identifies a bottleneck, compare a replacement against the Python adapter under equivalent conditions. Choose an extension or a separate executable only after evaluating cancellation, packaging and fault isolation. Retain the Python implementation as a fallback. No dashboard, API or database changes should be needed for an equivalent replacement.
