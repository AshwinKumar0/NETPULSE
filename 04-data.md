# NetPulse SQLite storage and retention

See the [first milestone contract](11-first-milestone.md) for implementation scope and the SQLite schema.

P07 requires searchable local history, configurable retention and a future synchronization path. Use globally unique IDs, UTC timestamps and explicit units. Show local time with offset in the UI.

| Entity | Core fields and relationships |
|---|---|
| Probe | ID, display name, installation type |
| Profile revision | ID, profile ID, revision, validated settings without secrets, creation time |
| Target | ID, group, hostname or address, endpoint role, enabled flag, override revision |
| Run | ID, probe ID, profile revision, mode, trigger, start, end, completion state, rule version |
| Run target | ID, run ID, target snapshot, with adapter, family and address on each observation |
| Observation | ID, run target ID, method, sequence, timestamp, value, unit, error, raw evidence |
| Finding | ID, run ID, scope, verdict, hypothesis, confidence, next step |
| Finding evidence | Finding ID, observation ID, supporting or contradicting role |
| Alert event | ID, incident key, state, severity, run ID, channel, delivery result |

Index runs by probe and time, run targets by target and family, observations by run target and sequence. Persist snapshot values so edits cannot change past results. Keep credentials outside profile exports and run snapshots.

## Retention and recovery

- Show the proposed cutoff, affected runs and estimated storage before applying policy changes. Automatic expiry is disabled until configured.
- Purge only finalized runs past the cutoff and dependent evidence in a transaction. Protect active runs. Rebuild derived baselines from eligible data. Leave independently exported reports alone.
- Back up before migrations, verify schema version and test restoration. Surface disk-full errors and incomplete records.
- Future sync should use stable IDs, idempotent uploads and explicit deletion policy. Decide central retention independently before enabling uploads.

## Proposed incident records (Q43)

Link incidents to runs through a many-to-many table. Store status, confirmed cause, verification evidence, actions, outcome and resolution time. Preserve each original finding and its rule version. Append dated reviews referencing the finding, incident, verdict and rationale. Keep proposed rule revisions separate from active rules with source cases, version, test results, approval decision and timestamp. Flag expired evidence when run retention removes details.

## Proposed offline storage (Q44)

Track source, version, publication date when known, import time and validation status for ASN, operator and guidance snapshots. Index historical DNS answers by probe, interface, resolver, name, record type and observation time. Retain returned TTLs. Index observed paths by probe, interface, destination address, family, method and time. Apply run retention to cached observations. Keep reference snapshots separate from run history.

## Proposed logging and export design (Q47)

Correlate separate log streams with timestamps and run IDs. Rotate and compress each stream independently. Keep raw test evidence under run retention so rotating logs cannot delete measurements. Exclude credentials from logs at every level. Build bundles from redacted copies of selected evidence, configuration and log entries. Exclude unprocessed archives and raw databases. If redaction fails, stop export and explain why. Leave local originals unchanged.

## Proposed endpoint history (Q60)

Keep endpoint origin, verification state, application role, evidence and first and last observation times. Store timestamped DNS and CDN observations separately from endpoint definitions. Record the curated revision and local overrides, including disabled targets. Preserve the definition used by past runs when the catalog updates.

## Endpoint review history (Q61)

Record discovery frequency, first and last seen times, source evidence, classification history and manual decisions. Keep manual rejection distinct from inactivity. Preserve the verification state used for each historical verdict.

## Baseline revisions (Q68)

Store a scope key, metric and unit, time zone, seasonal window, observation cutoff, eligible run count, exclusion counts, statistics, rule version and freeze or reset history. Link each finding to the effective revision or fixed fallback. Retain the summary used for a historical verdict with that verdict. Recompute active eligibility after retention changes. Mark a frozen reference stale if it no longer qualifies.

## Windows preview 0.9.0 · Monitor store

Separate data/monitoring.sqlite contains the current hostname and pause choice plus timestamped JSON samples keyed by host and UTC milliseconds. Samples include derived alert transitions. Delete samples older than seven days on startup and on each insert. Existing history.sqlite requires no migration. To roll back, close NetPulse and run the earlier build in its original folder. It ignores the separate monitor store.

## Windows preview 1.0.0 · Local management reports

The monitoring database adds fleet and preferences tables on launch. The existing config and samples tables keep their format. Unmodified older builds ignore the added tables. Every completed monitoring cycle replaces data/NetPulse-management.html with the current 24-hour snapshot. This local document retains monitored hostnames until replaced or removed. Exported copies remain under user control. No reports are sent externally.

## Windows preview 1.1.0 · Investigation evidence

New monitor samples can include TLS and response phase timings, a route adapter estimate, and an investigation object on confirmation. No table changes are required. Older samples remain readable without backfilling. The rolling management report includes evidence, suggested actions and participating hostnames. It does not include gateway addresses. Roll back by using the previous build with its original data folder.
