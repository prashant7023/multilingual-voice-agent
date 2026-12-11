-- Transactions now cover every product with an account number: savings accounts,
-- fixed deposits, loans and credit cards (decision 45). Each row carries the owner's
-- CIF ID so a query can filter by the session's customer without a join.

ALTER TABLE bank.transactions DROP CONSTRAINT IF EXISTS transactions_account_no_fkey;

ALTER TABLE bank.transactions
    ADD COLUMN cif_id   text NOT NULL REFERENCES bank.customers (cif_id),
    ADD COLUMN product  text NOT NULL
        CHECK (product IN ('savings', 'fixed_deposit', 'loan', 'credit_card'));

DROP INDEX IF EXISTS bank.transactions_account_no_txn_date_idx;
CREATE INDEX transactions_owner_idx
    ON bank.transactions (cif_id, product, account_no, txn_date DESC);

-- Credit card transactions are keyed by the card account number, never the card number.
ALTER TABLE bank.credit_cards
    ADD COLUMN card_account_no text UNIQUE;

COMMENT ON COLUMN bank.credit_cards.card_account_no IS
    'Card account number used in transaction history. Not the card number.';
