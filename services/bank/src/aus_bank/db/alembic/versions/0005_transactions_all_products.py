"""Transactions across savings, fixed deposits, loans and credit cards.

Revision ID: 0005
Revises: 0004
Created: 2026-12-11
"""

from aus_bank.db.sqlfile import run_sql, run_sql_file

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql_file("005_transactions_all_products.sql")


def downgrade() -> None:
    run_sql(
        """
        ALTER TABLE bank.credit_cards DROP COLUMN IF EXISTS card_account_no;
        DROP INDEX IF EXISTS bank.transactions_owner_idx;
        DELETE FROM bank.transactions WHERE product <> 'savings';
        ALTER TABLE bank.transactions DROP COLUMN IF EXISTS product;
        ALTER TABLE bank.transactions DROP COLUMN IF EXISTS cif_id;
        ALTER TABLE bank.transactions
            ADD CONSTRAINT transactions_account_no_fkey
            FOREIGN KEY (account_no) REFERENCES bank.accounts (account_no);
        CREATE INDEX ON bank.transactions (account_no, txn_date DESC);
        """
    )
