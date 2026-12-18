# NetPulse first milestone architecture and data contract

Version 1 • 16 December 2026 • Design baseline for the interactive prototype

## Scope

One local probe runs one manual Quick check of one hostname at a time. The first dashboard shows live progress, evidence and a saved JSON report. Standard, Deep, scheduled runs, advanced baselines and synchronization remain later features. The [architecture overview](02-architecture.md) and [storage roadmap](04-data.md) describe the larger product. This contract governs the first implementation.

## Runtime

1. Python starts the desktop host and acquires exclusive ownership of this probe's data store. A second instance opens the existing window or exits. Select pywebview with Edge Chromium first. Test PySide6 with Qt WebEngine if portability or window handling fails.
2. Open SQLite, check version and integrity, recover interrupted runs only after exclusive ownership. Use a per-user data directory for installed builds and a writable data folder beside the portable app. Never silently switch to an empty database when a selected store fails.
3. Run FastAPI in the same Python process on a dedicated event loop. Keep the native window on the main thread. Serve the compiled React assets and API from the same loopback origin on an OS-assigned port. Keep the server private to the desktop session. Require a fresh session credential supplied by the host for API calls, validate the host and origin, and keep credentials out of URLs, diagnostics and exports.
4. An application controller owns run state and cancellation. Measurement adapters perform bounded, independent checks. The controller serializes database writes through one writer and publishes results after commit. No network operation holds a database transaction open.
5. On close, reject new starts, cancel pending probes, stop child processes, commit available evidence, finalize the run, close SQLite and stop the server. No background service persists.

## Local HTTP contract

All routes use the /api/v1 prefix. Return UTC millisecond timestamps and stable string IDs. Use a structured error with code, message and optional run_id. Keep the API local. Do not expose shell commands, arbitrary file paths or raw SQL.

| Method and path | Contract |
|---|---|
| GET /capabilities | Available adapters, address families and supported checks with limitations |
| POST /runs | Accept hostname, profile revision ID, mode and interface preference. Validate a single hostname and reject unsupported modes. Return 202 with run ID after the initial commit. Return 409 when another run is active and 422 for invalid input. |
| GET /runs | Return recent summaries ordered by start time and ID, with a cursor for older records |
| GET /runs/{id} | Return run state, target snapshot, ordered observations, findings and evidence links. Unknown IDs return 404. |
| POST /runs/{id}/cancel | Request cancellation once. Repeated requests return current state. A terminal state stays unchanged. |
| GET /runs/{id}/report | For a closed run return versioned JSON from the persisted snapshot. Return 409 while active. No repeat measurement. |

The first UI polls the active run once per second, stops on terminal state and refreshes after an interrupted connection. This interval is a UI choice and independent of probe sampling. Export writes through a native save dialog. External sharing requires redaction under P08.

## Measurement contract

Capture adapter and local context, resolve addresses, then collect ICMP and HTTPS independently for eligible families. A failed ping never suppresses HTTPS. Preserve hostname verification when testing a specific address. Use the [measurement standards](10-measurement-standards.md) for timing and interpretation.

Store one observation per attempt or unavailable phase. Use method-specific detail objects with an explicit version. DNS stores record type, answers and observed status. ICMP stores attempt number and timeout. HTTPS stores HTTP status, TLS validation, timing origins and measured phase values in microseconds. Omit sensitive headers and bodies. Errors carry a stable reason code. Missing durations are null. Only measured values may be zero.

A run can end complete with failed service checks. Partial means collection was interrupted or incomplete, cancelled means user cancellation, and failed means the controller could not execute the plan. Unrated means a metric has no applicable threshold. Inconclusive means evidence cannot settle the question.

## SQLite v1

Use [001.sql](design/001.sql) once for an empty database. Require STRICT table and JSON support and enable foreign keys on every connection. Back up existing stores before any future migration. Refuse unknown newer versions without mutation.

- The application generates UUIDs. Run and observation timestamps use UTC epoch milliseconds. Measure elapsed time with a monotonic clock. Record the probe time zone separately.
- One probe and an immutable profile revision identify a run. Run context includes a snapshot of the probe label, selected interface, effective budgets and adapter state. Run targets exist before resolution. Store actual address family, address and adapter on each observation so failed DNS does not require a fictitious IP.
- Commit the run and target together. Allocate sequence values in writer order. Persist findings, evidence links and terminal state atomically. A composite foreign key prevents cross-run evidence links. The repository must reject late child writes after finalization. The SQL trigger protects the closed run row only.
- On exclusive restart, mark abandoned running records partial with an interruption reason. Preserve the last observation time separately from recovery time. Never invent missing results.
- Disable automatic expiry until a retention policy is configured. Purge only finalized runs in one transaction. Dependent targets, observations, findings and links cascade. Profiles and independent exports remain.
- Future catalog, incident, baseline and notification tables require separate migrations. Never reconstruct historical reports from newer settings.

## Verification boundary

Run python -B design/verify_schema.py from the NetPulse folder. Six disposable SQLite tests cover schema integrity, evidence isolation, missing timing, terminal state, active-run protection, recovery, retention and backup. These tests exercise SQL directly. They do not verify the application, network adapters, packaging, Windows display behavior or process shutdown.

## Measurement adapter contract (Q69)

The Python controller passes a validated target, method, address family, interface preference, timeout, remaining budget and cancellation signal to an adapter. The adapter returns observations with method, actual endpoint, interface, timing origin, measured duration, outcome and evidence. Preserve absent values and error reasons. The controller assigns IDs and sequence numbers, persists observations and invokes analysis. Adapters never write SQLite, assign verdicts or call the UI.

Implement this boundary in Python. Defer any native binding or subprocess protocol until a measured bottleneck warrants a Rust prototype.
