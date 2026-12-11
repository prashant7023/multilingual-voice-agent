"""Bank service entry point: `uv run poe bank`."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from aus_bank.api import console, demo, health, session, tools
from aus_bank.audit.writer import PostgresAuditWriter
from aus_bank.config import BankSettings, get_settings
from aus_bank.control.policy import get_policy
from aus_bank.control.registry import load_handlers
from aus_bank.control.sessions import PostgresSessionStore
from aus_bank.db.pool import close_pool, open_pool
from aus_shared import SIMULATED_LABEL

log = logging.getLogger("aus_bank")


def create_app(settings: BankSettings | None = None) -> FastAPI:
    settings = settings or get_settings()
    load_handlers()
    get_policy()  # fail fast on a broken policy file

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.db = (
            await open_pool(settings.database_url.get_secret_value())
            if settings.db_connect_on_startup
            else None
        )
        app.state.sessions = PostgresSessionStore(app.state.db)
        app.state.audit = PostgresAuditWriter(
            app.state.db, settings.audit_hash_salt.get_secret_value().encode()
        )
        yield
        await close_pool(app.state.db)

    app = FastAPI(
        title=SIMULATED_LABEL,
        description="Control layer and mock core banking for AU Saathi. Synthetic data only.",
        version="0.1.0",
        lifespan=lifespan,
    )
    for module in (health, tools, session, console, demo):
        app.include_router(module.router)
    return app


app = create_app()
