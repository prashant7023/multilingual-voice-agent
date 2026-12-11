"""Alembic environment. Migrations are hand-written SQL (see ../sql/); there are no ORM models.

The service itself talks to the database with asyncpg. Alembic uses the synchronous psycopg
driver only to apply migrations, as the project's `postgres` user (DATABASE_ADMIN_URL).
"""

from alembic import context
from sqlalchemy import create_engine, pool

from aus_bank.config import get_settings
from aus_bank.db.pool import connect_kwargs


def _admin_url() -> str:
    url = context.config.get_main_option("sqlalchemy.url") or (
        get_settings().database_admin_url.get_secret_value()
    )
    if not url:
        raise RuntimeError("DATABASE_ADMIN_URL is not set in .env")
    return url


def run_migrations_online() -> None:
    url = _admin_url()
    connect_args = {"sslmode": "require"} if connect_kwargs(url).get("ssl") else {}
    engine = create_engine(
        url.replace("postgresql://", "postgresql+psycopg://", 1),
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=None,
            transaction_per_migration=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("Offline SQL generation is not used: the migrations are SQL already.")
run_migrations_online()
