-- Control-layer state: sessions, verification, pending actions, demo support.

CREATE SCHEMA IF NOT EXISTS control;

CREATE TABLE control.sessions (
    call_id          text PRIMARY KEY,
    interaction_id   text NOT NULL UNIQUE,
    channel          text NOT NULL,
    caller_hash      bytea,                      -- keyed hash of the caller's number
    cif_id           text REFERENCES bank.customers (cif_id),
    auth_level       smallint NOT NULL DEFAULT 0 CHECK (auth_level BETWEEN 0 AND 3),
    auth_method      text,
    failed_attempts  smallint NOT NULL DEFAULT 0,
    reply_language   text,
    started_at       timestamptz NOT NULL DEFAULT now(),
    expires_at       timestamptz NOT NULL,
    ended_at         timestamptz
);

-- Lockout follows the customer across calls, not just the call.
CREATE TABLE control.verification_locks (
    cif_id        text PRIMARY KEY REFERENCES bank.customers (cif_id),
    locked_until  timestamptz NOT NULL
);

CREATE TABLE control.pending_actions (
    pending_id     uuid PRIMARY KEY,
    call_id        text NOT NULL REFERENCES control.sessions (call_id),
    cif_id         text NOT NULL REFERENCES bank.customers (cif_id),
    card_kind      text NOT NULL CHECK (card_kind IN ('debit', 'credit')),
    card_id        text NOT NULL,
    action         text NOT NULL,
    channel        text,
    readback_text  text NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    expires_at     timestamptz NOT NULL,
    used_at        timestamptz,
    result         jsonb                         -- stored so a retried confirm is idempotent
);

CREATE TABLE control.otp_challenges (
    challenge_id  uuid PRIMARY KEY,
    call_id       text NOT NULL REFERENCES control.sessions (call_id),
    cif_id        text NOT NULL REFERENCES bank.customers (cif_id),
    code_hash     bytea NOT NULL,                -- the code itself is never stored
    created_at    timestamptz NOT NULL DEFAULT now(),
    expires_at    timestamptz NOT NULL,
    attempts      smallint NOT NULL DEFAULT 0,
    passed_at     timestamptz
);

-- Judges call from phones that are not in the data: the console binds a number
-- to a synthetic customer for a limited time. Logged as a simulated registration.
CREATE TABLE control.demo_bindings (
    phone_hash   bytea PRIMARY KEY,
    phone_last4  char(4) NOT NULL,
    cif_id       text NOT NULL REFERENCES bank.customers (cif_id),
    created_at   timestamptz NOT NULL DEFAULT now(),
    expires_at   timestamptz NOT NULL
);

-- Simulated SMS: confirmations and one-time codes, shown in the console. Nothing is sent.
CREATE TABLE control.notifications (
    notification_id  bigserial PRIMARY KEY,
    cif_id           text NOT NULL REFERENCES bank.customers (cif_id),
    call_id          text,
    kind             text NOT NULL CHECK (kind IN ('card_status', 'otp', 'transfer', 'callback')),
    body             text NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE control.handoffs (
    handoff_id      uuid PRIMARY KEY,
    call_id         text NOT NULL REFERENCES control.sessions (call_id),
    department      text NOT NULL,
    reason          text NOT NULL,
    packet          jsonb NOT NULL,
    status          text NOT NULL DEFAULT 'ringing'
                    CHECK (status IN ('ringing', 'accepted', 'resolved', 'failed', 'callback')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    accepted_at     timestamptz,
    resolved_at     timestamptz
);

CREATE TABLE control.callbacks (
    callback_id   uuid PRIMARY KEY,
    call_id       text NOT NULL REFERENCES control.sessions (call_id),
    department    text NOT NULL,
    reference     text NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now()
);
