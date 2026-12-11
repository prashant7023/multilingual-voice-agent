"""Runs against the Supabase database in .env: uv run poe test-db

Each test works inside a transaction that is rolled back, apart from the migrations themselves.
"""

import asyncio

import asyncpg
import pytest

from aus_bank.config import get_settings
from aus_bank.db.migrate import migrate
from aus_bank.db.pool import connect_kwargs

pytestmark = pytest.mark.db

settings = get_settings()
ADMIN_DSN = settings.database_admin_url.get_secret_value()
APP_DSN = settings.database_url.get_secret_value()


class _Rollback(Exception):
    pass


@pytest.mark.skipif(not ADMIN_DSN, reason="DATABASE_ADMIN_URL not set in .env")
async def test_schema_applies_and_audit_is_append_only():
    await asyncio.to_thread(migrate)
    conn = await asyncpg.connect(ADMIN_DSN, **connect_kwargs(ADMIN_DSN))
    try:
        tables = {
            f"{r['table_schema']}.{r['table_name']}"
            for r in await conn.fetch(
                "SELECT table_schema, table_name FROM information_schema.tables"
                " WHERE table_schema IN ('bank', 'control', 'audit')"
            )
        }
        for expected in (
            "bank.customers",
            "bank.debit_cards",
            "bank.transactions",
            "control.sessions",
            "control.pending_actions",
            "audit.events",
            "audit.interactions",
        ):
            assert expected in tables

        try:
            async with conn.transaction():
                await conn.execute(
                    "INSERT INTO audit.interactions (interaction_id, call_id, channel)"
                    " VALUES ('AU-MIGTEST', 'mig-test', 'eval_text')"
                )
                await conn.execute(
                    "INSERT INTO audit.events (interaction_id, seq, actor, type, hash)"
                    " VALUES ('AU-MIGTEST', 1, 'system', 'call.started', '\\x00')"
                )
                with pytest.raises(asyncpg.RaiseError, match="append-only"):
                    await conn.execute("UPDATE audit.events SET actor = 'agent'")
                raise _Rollback
        except _Rollback:
            pass
    finally:
        await conn.close()


@pytest.mark.skipif(not APP_DSN, reason="DATABASE_URL not set in .env")
async def test_app_role_cannot_alter_balances():
    conn = await asyncpg.connect(APP_DSN, **connect_kwargs(APP_DSN))
    try:
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await conn.execute("UPDATE bank.accounts SET balance = 0")
    finally:
        await conn.close()
