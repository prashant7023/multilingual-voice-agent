-- Least-privilege roles. Passwords are set by migrate.py from settings, never stored here.
--   aus_app      the bank service: reads bank data, changes card state, writes control state,
--                appends audit events. Cannot alter audit history (trigger) or schema.
--   aus_console  the console API: read-only.

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'aus_app') THEN
        CREATE ROLE aus_app NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'aus_console') THEN
        CREATE ROLE aus_console NOLOGIN;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA bank, control, audit TO aus_app, aus_console;

-- Bank data: read everything; only card state may change.
GRANT SELECT ON ALL TABLES IN SCHEMA bank TO aus_app;
GRANT UPDATE (status, ecom_on, pos_on, atm_on, updated_at) ON bank.debit_cards TO aus_app;
GRANT UPDATE (status, updated_at) ON bank.credit_cards TO aus_app;
GRANT UPDATE (preferred_language) ON bank.customers TO aus_app;

-- Control state: full use.
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA control TO aus_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA control TO aus_app;

-- Audit: insert and read events; interactions and turns are updated as the call progresses.
GRANT SELECT, INSERT ON audit.events TO aus_app;
GRANT SELECT, INSERT, UPDATE ON audit.interactions, audit.turns TO aus_app;

-- Console: read-only everywhere.
GRANT SELECT ON ALL TABLES IN SCHEMA bank, control, audit TO aus_console;
