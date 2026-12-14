"""Card baseline for the console's one-click demo reset.

Revision ID: 0007
Revises: 0006
Created: 2026-12-14
"""

from aus_bank.db.sqlfile import run_sql, run_sql_file

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql_file("007_card_baseline.sql")


def downgrade() -> None:
    run_sql("DROP TABLE IF EXISTS bank.card_baseline;")
