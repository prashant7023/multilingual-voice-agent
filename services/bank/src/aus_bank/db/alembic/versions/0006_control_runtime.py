"""Control runtime: interaction ID sequence, session keypad state and disposition.

Revision ID: 0006
Revises: 0005
Created: 2026-12-12
"""

from aus_bank.db.sqlfile import run_sql, run_sql_file

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql_file("006_control_runtime.sql")


def downgrade() -> None:
    run_sql(
        """
        ALTER TABLE control.sessions DROP COLUMN IF EXISTS awaiting;
        ALTER TABLE control.sessions DROP COLUMN IF EXISTS disposition;
        ALTER TABLE control.notifications DROP CONSTRAINT IF EXISTS notifications_kind_check;
        ALTER TABLE control.notifications ADD CONSTRAINT notifications_kind_check
            CHECK (kind IN ('card_status', 'otp', 'transfer', 'callback'));
        DROP SEQUENCE IF EXISTS audit.interaction_seq;
        """
    )
