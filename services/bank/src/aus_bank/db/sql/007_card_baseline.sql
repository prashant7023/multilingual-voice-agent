-- Card state as loaded from the workbook, so the console can put demo customers back
-- without the admin role. Written by the loader (aus-mockdata load / baseline); the
-- service only reads it and copies it back onto bank.debit_cards and bank.credit_cards,
-- which it may already update (004_roles.sql).

CREATE TABLE bank.card_baseline (
    card_id   text PRIMARY KEY,
    card_kind text NOT NULL CHECK (card_kind IN ('debit', 'credit')),
    status    text NOT NULL,
    ecom_on   boolean,                -- debit cards only
    pos_on    boolean,
    atm_on    boolean
);

GRANT SELECT ON bank.card_baseline TO aus_app, aus_console;
