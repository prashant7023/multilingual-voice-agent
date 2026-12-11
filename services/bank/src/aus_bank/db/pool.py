"""Connection pool lifecycle, for Supabase PostgreSQL.

Supabase notes:
- Use the session pooler (port 5432) or the direct connection. The transaction pooler
  (port 6543) does not support prepared statements, so the statement cache is switched
  off automatically when that port is used.
- Remote connections always use TLS.
"""

import logging
from urllib.parse import urlparse

import asyncpg

log = logging.getLogger(__name__)

TRANSACTION_POOLER_PORT = 6543
_LOCAL = {"localhost", "127.0.0.1", "::1"}


def connect_kwargs(dsn: str) -> dict:
    url = urlparse(dsn)
    kwargs: dict = {}
    if url.hostname not in _LOCAL and "sslmode" not in (url.query or ""):
        kwargs["ssl"] = "require"
    if url.port == TRANSACTION_POOLER_PORT:
        kwargs["statement_cache_size"] = 0
    return kwargs


async def open_pool(dsn: str) -> asyncpg.Pool | None:
    """Open the pool, or return None if the database is unreachable or not configured.

    The service still starts without a database so health checks can report the problem;
    /ready returns 503 until the pool exists.
    """
    if not dsn:
        log.error("DATABASE_URL is not set; see .env.example")
        return None
    try:
        return await asyncpg.create_pool(
            dsn, min_size=1, max_size=5, command_timeout=5, **connect_kwargs(dsn)
        )
    except (OSError, asyncpg.PostgresError) as exc:
        log.error("Database unreachable at startup: %s", exc)
        return None


async def close_pool(pool: asyncpg.Pool | None) -> None:
    if pool is not None:
        await pool.close()
