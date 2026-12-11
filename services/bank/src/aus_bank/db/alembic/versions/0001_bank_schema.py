"""Mock AU Core Banking (SIMULATED): customers, accounts, deposits, loans, cards, transactions.

Revision ID: 0001
Revises:
Created: 2026-12-11
"""

from aus_bank.db.sqlfile import run_sql, run_sql_file

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql_file("001_bank.sql")


def downgrade() -> None:
    run_sql("DROP SCHEMA IF EXISTS bank CASCADE;")
