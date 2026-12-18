-- NetPulse v1. Apply once to an empty store. Enable foreign keys on every connection.
PRAGMA foreign_keys = ON;
BEGIN IMMEDIATE;
CREATE TABLE probe (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    edition TEXT NOT NULL CHECK (edition IN ('installed','portable'))
) STRICT;

CREATE TABLE profile_revision (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision > 0),
    created_ms INTEGER NOT NULL,
    settings TEXT NOT NULL CHECK (json_valid(settings) AND json_type(settings)='object'),
    UNIQUE (profile_id,revision)
) STRICT;
CREATE TRIGGER fixed_profile BEFORE UPDATE ON profile_revision
BEGIN SELECT RAISE(ABORT,'Create a new revision'); END;

CREATE TABLE run (
    id TEXT PRIMARY KEY,
    probe_id TEXT NOT NULL REFERENCES probe(id),
    profile_revision_id TEXT NOT NULL REFERENCES profile_revision(id),
    started_ms INTEGER NOT NULL,
    ended_ms INTEGER,
    zone TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('quick','standard','deep')),
    source TEXT NOT NULL CHECK (source IN ('manual','scheduled')),
    state TEXT NOT NULL CHECK (state IN ('running','complete','partial','cancelled','failed')),
    rules_version TEXT NOT NULL,
    context TEXT NOT NULL CHECK (json_valid(context) AND json_type(context)='object'),
    end_reason TEXT,
    CHECK ((state='running') = (ended_ms IS NULL)),
    CHECK (ended_ms IS NULL OR ended_ms >= started_ms)
) STRICT;
CREATE INDEX run_history ON run(probe_id,started_ms DESC);
CREATE UNIQUE INDEX one_active_per_probe ON run(probe_id) WHERE state='running';
CREATE TRIGGER protect_active BEFORE DELETE ON run WHEN OLD.state='running'
BEGIN SELECT RAISE(ABORT,'Cannot purge active run'); END;
CREATE TRIGGER fixed_run BEFORE UPDATE ON run WHEN OLD.state <> 'running'
BEGIN SELECT RAISE(ABORT,'Run already closed'); END;

CREATE TABLE run_target (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES run(id) ON DELETE CASCADE,
    hostname TEXT NOT NULL CHECK(length(trim(hostname))>0),
    snapshot TEXT NOT NULL CHECK(json_valid(snapshot) AND json_type(snapshot)='object'),
    UNIQUE(run_id,id)
) STRICT;
CREATE INDEX target_history ON run_target(hostname,run_id);

CREATE TABLE observation (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    seq INTEGER NOT NULL CHECK (seq >= 0),
    observed_ms INTEGER NOT NULL,
    method TEXT NOT NULL,
    family INTEGER CHECK (family IN (4,6)),
    remote_ip TEXT,
    adapter TEXT,
    outcome TEXT NOT NULL CHECK(outcome IN ('observed','timeout','error','skipped','unavailable','cancelled')),
    duration_us INTEGER CHECK(duration_us >= 0),
    detail TEXT NOT NULL CHECK(json_valid(detail) AND json_type(detail)='object'),
    FOREIGN KEY(run_id,target_id) REFERENCES run_target(run_id,id) ON DELETE CASCADE,
    UNIQUE(run_id,id),
    UNIQUE(run_id,seq)
) STRICT;
CREATE INDEX evidence_lookup ON observation(run_id,target_id,family,method);

CREATE TABLE finding (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES run(id) ON DELETE CASCADE,
    target_id TEXT,
    scope TEXT NOT NULL,
    verdict TEXT NOT NULL CHECK(verdict IN ('good','warning','bad','inconclusive','unrated')),
    confidence TEXT CHECK(confidence IN ('low','medium','high')),
    explanation TEXT NOT NULL,
    next_step TEXT,
    FOREIGN KEY(run_id,target_id) REFERENCES run_target(run_id,id) ON DELETE CASCADE,
    UNIQUE(run_id,id)
) STRICT;
CREATE TABLE finding_evidence (
    run_id TEXT NOT NULL,
    finding_id TEXT NOT NULL,
    observation_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('supports','contradicts')),
    PRIMARY KEY(run_id,finding_id,observation_id),
    FOREIGN KEY(run_id,finding_id) REFERENCES finding(run_id,id) ON DELETE CASCADE,
    FOREIGN KEY(run_id,observation_id) REFERENCES observation(run_id,id) ON DELETE CASCADE
) STRICT;
CREATE INDEX evidence_reverse ON finding_evidence(run_id,observation_id);
PRAGMA user_version = 1;
COMMIT;
