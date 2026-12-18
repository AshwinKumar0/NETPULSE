# Work on one question at a time

Use your own fork and a separate working branch. Read [AGENTS.md](AGENTS.md), [PROJECT-PLAN.md](PROJECT-PLAN.md) and [the handoff](RELEASE-HANDOFF.md). Do not share customer data or grant an agent wider access than the task needs.

## First branch

```powershell
git fetch origin
git switch main
git pull --ff-only
git switch -c codex/p07-retention-review
```

For the offline Git bundle, clone it into a new directory with `git clone -b main ../NetPulse.bundle NetPulse-review`. Skip the remote synchronization commands until the owner has configured a remote. Never share a working branch between concurrent agents.

## Prepare a Windows development copy

Use Python 3.12, Node 24 and Chrome for the browser test. Place the verified portable ZIP in a sibling Release folder. The restore command copies only three pinned lookup databases. Supply a different ZIP path as its first argument if needed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-lock.txt
.\.venv\Scripts\python tools/restore_resources.py
Push-Location prototype
npm.cmd ci
npm.cmd run live
Pop-Location
.\.venv\Scripts\python -m pytest -q tests
.\.venv\Scripts\python tools/demo.py
Push-Location prototype
node workflow.cjs
Pop-Location
```

The demo writes synthetic fixtures and captures to an ignored directory. For local Windows testing run `tests/workflow_smoke.py` and `tests/incident_smoke.py` with the virtual environment Python in a disposable interactive session. The first opens native Save As dialogs. Avoid entering input while it runs. A normal desktop launch, live test and older desktop smoke script can generate network traffic.

## Review discipline

1. Pick one requirement ID and a failing example. Identify the expected evidence and what would disprove the explanation.
2. Reproduce offline. Preserve raw observations, skip reasons, units, timestamps, attribution and earlier saved reports. Never infer a healthy result from a missing value.
3. Make a small reversible change. Add a regression test. For storage changes, demonstrate backup, old data compatibility and rollback. For frontend changes, inspect both themes and narrow and wide windows.
4. Run the commands above. Inspect staged files with `git diff --cached --stat`. Exclude screenshots with real data, credentials, raw logs, binaries, local caches and signing material.
5. Update the tracker with observed results, limitations and the next acceptance check. Push only to your fork when permitted. Open a draft pull request against main. A human owner reviews changes to scoring, privileges, migrations and distribution.

## Suggested handoff to another agent

> Read AGENTS.md and PROJECT-PLAN.md. Create a unique codex/ branch from main. Audit P07 using synthetic histories only. Identify the retention behavior in the current code, propose a reversible policy and add tests for preserving evidence. Do not delete data, change defaults, publish anything or merge. Report files, tests, gaps and the next decision.

## Automation and release boundaries

The review workflow builds the frontend and runs the synthetic browser path on Windows. The parallel python-regressions job verifies the portable archive checksum, restores only the three lookup databases and runs all pytest tests on Windows. At least 180 must run with no skips. Run the same suite locally before submission. Never use privileged pull_request_target workflows for untrusted code. Only enable hosted CI if the owner authorizes that environment.

The archived setup recipe expects the original packaging layout. For a clean release, use build-portable.ps1 after restoring databases and building dependencies. Package the new timestamped NetPulse directory with design/archive.py and pass a fresh ZIP path as its second argument. Supply NSIS and review input paths in make_setup.py, setup.nsi and tests/setup_smoke.py. The isolated upgrade test needs the old installation payload. See RELEASE-HANDOFF.md. Do not relabel an existing ZIP as a fresh build.
