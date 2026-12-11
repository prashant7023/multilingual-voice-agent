"""Audit trail: interactions, append-only hash-chained events, redacted turns.

Revision ID: 0003
Revises: 0002
Created: 2026-12-11
"""

from aus_bank.db.sqlfile import run_sql, run_sql_file

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql_file("003_audit.sql")


def downgrade() -> None:
    run_sql("DROP SCHEMA IF EXISTS audit CASCADE;")
