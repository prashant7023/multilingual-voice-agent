-- Audit trail: one interaction record per call plus an append-only, hash-chained event log.

CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE audit.interactions (
    interaction_id     text PRIMARY KEY,         -- e.g. AU-20261214-000042
    call_id            text NOT NULL UNIQUE,
    channel            text NOT NULL,
    caller_masked      text,                     -- e.g. XXXXXX4821
    cif_id             text,
    synthetic          boolean NOT NULL DEFAULT false,  -- true for eval traffic
    started_at         timestamptz NOT NULL DEFAULT now(),
    ended_at           timestamptz,
    first_response_ms  integer,
    languages          text[] NOT NULL DEFAULT '{}',
    auth_level_max     smallint NOT NULL DEFAULT 0,
    auth_method        text,
    intents            jsonb NOT NULL DEFAULT '[]',
    actions            jsonb NOT NULL DEFAULT '[]',
    escalation         jsonb,
    disposition        text CHECK (disposition IN ('answered', 'completed', 'transferred', 'abandoned')),
    quality            jsonb NOT NULL DEFAULT '{}',   -- clarifications, repairs, barge-ins, friction
    latency            jsonb NOT NULL DEFAULT '{}',   -- p50/p95 and per-stage averages
    cost_inr           numeric(10, 2),
    summary            text
);
CREATE INDEX ON audit.interactions (started_at DESC);

CREATE TABLE audit.events (
    interaction_id  text NOT NULL REFERENCES audit.interactions (interaction_id),
    seq             integer NOT NULL,
    ts              timestamptz NOT NULL DEFAULT clock_timestamp(),
    actor           text NOT NULL,
    type            text NOT NULL,
    tool            text,
    args_masked     jsonb,
    decision        text,
    reason          text,
    auth_level      smallint,
    result_summary  jsonb,
    latency_ms      integer,
    error           text,
    prev_hash       bytea,
    hash            bytea NOT NULL,
    PRIMARY KEY (interaction_id, seq)
);

-- Redacted transcript turns for the console and the post-call worker.
CREATE TABLE audit.turns (
    interaction_id  text NOT NULL REFERENCES audit.interactions (interaction_id),
    seq             integer NOT NULL,
    ts              timestamptz NOT NULL DEFAULT clock_timestamp(),
    speaker         text NOT NULL CHECK (speaker IN ('caller', 'agent', 'human')),
    text_redacted   text NOT NULL,
    language        text,
    stage_ms        jsonb,                       -- end_of_speech, stt, llm, tool, tts
    PRIMARY KEY (interaction_id, seq)
);

-- Append-only: no role may change or remove an event, whatever its grants.
CREATE FUNCTION audit.forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit.events is append-only (% blocked)', TG_OP;
END;
$$;

CREATE TRIGGER events_append_only
    BEFORE UPDATE OR DELETE ON audit.events
    FOR EACH ROW EXECUTE FUNCTION audit.forbid_change();

CREATE TRIGGER events_no_truncate
    BEFORE TRUNCATE ON audit.events
    FOR EACH STATEMENT EXECUTE FUNCTION audit.forbid_change();
