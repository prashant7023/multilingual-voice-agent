-- Runtime support for the Phase 3 control layer.

-- Interaction IDs like AU-20261214-000042 come from one sequence.
CREATE SEQUENCE IF NOT EXISTS audit.interaction_seq;
GRANT USAGE, SELECT ON SEQUENCE audit.interaction_seq TO aus_app;

-- What the call is waiting for on the keypad: 'verification', 'otp' or nothing.
ALTER TABLE control.sessions
    ADD COLUMN awaiting text CHECK (awaiting IN ('verification', 'otp')),
    ADD COLUMN disposition text
        CHECK (disposition IN ('answered', 'completed', 'transferred', 'abandoned'));

-- One-time codes are never stored, so the simulated SMS inbox keeps them in memory only.
ALTER TABLE control.notifications DROP CONSTRAINT IF EXISTS notifications_kind_check;
ALTER TABLE control.notifications
    ADD CONSTRAINT notifications_kind_check
    CHECK (kind IN ('card_status', 'transfer', 'callback'));

-- The control layer locks a card row while it changes it.
GRANT SELECT ON bank.debit_cards, bank.credit_cards TO aus_app;
