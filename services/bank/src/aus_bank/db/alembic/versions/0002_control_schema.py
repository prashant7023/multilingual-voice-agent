"""Control-layer state: sessions, verification locks, pending actions, OTPs, demo bindings.

Revision ID: 0002
Revises: 0001
Created: 2026-12-11
"""

from aus_bank.db.sqlfile import run_sql, run_sql_file

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql_file("002_control.sql")


def downgrade() -> None:
    run_sql("DROP SCHEMA IF EXISTS control CASCADE;")
