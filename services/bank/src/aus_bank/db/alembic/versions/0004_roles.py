"""Least-privilege roles aus_app and aus_console. Passwords are set by migrate.py.

Warning: downgrading past this revision drops the roles. Supabase's pooler keeps connections
for the old role for about a minute afterwards ("invalid role OID"), so wait before reconnecting.

Revision ID: 0004
Revises: 0003
Created: 2026-12-11
"""

from aus_bank.db.sqlfile import run_sql, run_sql_file

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql_file("004_roles.sql")


def downgrade() -> None:
    run_sql(
        """
        DO $$
        DECLARE r text;
        BEGIN
            FOREACH r IN ARRAY ARRAY['aus_app', 'aus_console'] LOOP
                IF EXISTS (SELECT FROM pg_roles WHERE rolname = r) THEN
                    EXECUTE format(
                        'REVOKE ALL ON ALL TABLES IN SCHEMA bank, control, audit FROM %I', r);
                    EXECUTE format(
                        'REVOKE ALL ON ALL SEQUENCES IN SCHEMA control FROM %I', r);
                    EXECUTE format('REVOKE USAGE ON SCHEMA bank, control, audit FROM %I', r);
                    EXECUTE format('DROP ROLE %I', r);
                END IF;
            END LOOP;
        END
        $$;
        """
    )
