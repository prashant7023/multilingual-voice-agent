"""Upgrade the Supabase database to the latest Alembic revision, then set role passwords.

Run with: uv run poe db-migrate
(needs DATABASE_ADMIN_URL, DATABASE_APP_PASSWORD and DATABASE_CONSOLE_PASSWORD in .env)
"""

import logging
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config

from aus_bank.config import get_settings
from aus_bank.db.pool import connect_kwargs

ALEMBIC_DIR = Path(__file__).parent / "alembic"
log = logging.getLogger("migrate")


class NotConfigured(RuntimeError):
    pass


def alembic_config(admin_dsn: str | None = None) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(ALEMBIC_DIR))
    if admin_dsn:
        cfg.set_main_option("sqlalchemy.url", admin_dsn.replace("%", "%%"))
    return cfg


def migrate(
    admin_dsn: str | None = None, revision: str = "head", rotate_passwords: bool = False
) -> None:
    """Upgrade, then set role passwords only for roles that cannot log in yet (new roles),
    or for all roles when rotate_passwords is True.

    Re-setting an unchanged password still writes a new hash, and Supabase's pooler keeps
    checking logins against the old one for a while, so routine runs must not touch them.
    """
    settings = get_settings()
    dsn = admin_dsn or settings.database_admin_url.get_secret_value()
    app_pw = settings.database_app_password.get_secret_value()
    console_pw = settings.database_console_password.get_secret_value()
    if not dsn or not app_pw or not console_pw:
        raise NotConfigured(
            "Set DATABASE_ADMIN_URL, DATABASE_APP_PASSWORD and DATABASE_CONSOLE_PASSWORD in .env"
        )

    command.upgrade(alembic_config(dsn), revision)

    # Login passwords come from settings, never from migration files.
    sslmode = "require" if connect_kwargs(dsn).get("ssl") else "prefer"
    with psycopg.connect(dsn, sslmode=sslmode, autocommit=True) as conn:
        for role, password in (("aus_app", app_pw), ("aus_console", console_pw)):
            can_login = conn.execute(
                "SELECT rolcanlogin FROM pg_roles WHERE rolname = %s", (role,)
            ).fetchone()[0]
            if rotate_passwords or not can_login:
                conn.execute(f"ALTER ROLE {role} LOGIN PASSWORD '{_quote(password)}'")
                log.info("set password for %s", role)
        # Supabase's public API roles must not read Alembic's bookkeeping table.
        conn.execute("ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY")


def _quote(value: str) -> str:
    return value.replace("'", "''")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    import sys

    rotate = "--rotate-passwords" in sys.argv
    try:
        migrate(rotate_passwords=rotate)
    except NotConfigured as exc:
        raise SystemExit(str(exc)) from None
    print("Database is at the latest revision." + (" Role passwords rotated." if rotate else ""))


if __name__ == "__main__":
    main()
