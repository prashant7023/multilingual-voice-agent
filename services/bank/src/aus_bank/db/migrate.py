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


def migrate(admin_dsn: str | None = None, revision: str = "head") -> None:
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
        conn.execute(f"ALTER ROLE aus_app LOGIN PASSWORD '{_quote(app_pw)}'")
        conn.execute(f"ALTER ROLE aus_console LOGIN PASSWORD '{_quote(console_pw)}'")
        # Supabase's public API roles must not read Alembic's bookkeeping table.
        conn.execute("ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY")


def _quote(value: str) -> str:
    return value.replace("'", "''")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        migrate()
    except NotConfigured as exc:
        raise SystemExit(str(exc)) from None
    print("Database is at the latest revision; role passwords set.")


if __name__ == "__main__":
    main()
