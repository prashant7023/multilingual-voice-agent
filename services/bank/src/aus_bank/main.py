"""Bank service entry point: `uv run poe bank`."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from aus_bank.api import console, demo, health, session, tools, try_call
from aus_bank.audit.writer import PostgresAuditWriter
from aus_bank.config import BankSettings, get_settings
from aus_bank.control.policy import get_policy
from aus_bank.control.registry import load_handlers
from aus_bank.control.sessions import PostgresSessionStore
from aus_bank.db.pool import close_pool, open_pool
from aus_bank.knowledge.store import KnowledgeStore
from aus_bank.live import LiveBus
from aus_bank.security.pii import PiiKeys
from aus_shared import SIMULATED_LABEL

log = logging.getLogger("aus_bank")


def _keys(settings: BankSettings) -> PiiKeys | None:
    try:
        return PiiKeys.from_settings(settings)
    except RuntimeError as exc:
        log.error("%s; callers cannot be recognised or verified", exc)
        return None


def _knowledge() -> KnowledgeStore | None:
    try:
        return KnowledgeStore().load()
    except FileNotFoundError:
        log.error("kb/built is missing; run `uv run poe kb-build`")
        return None


def create_app(settings: BankSettings | None = None) -> FastAPI:
    settings = settings or get_settings()
    load_handlers()
    policy = get_policy()  # fail fast on a broken policy file

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.db = (
            await open_pool(settings.database_url.get_secret_value())
            if settings.db_connect_on_startup
            else None
        )
        app.state.keys = _keys(settings)
        app.state.knowledge = _knowledge()
        app.state.live = LiveBus()
        app.state.audit = PostgresAuditWriter(
            app.state.db, settings.audit_hash_salt.get_secret_value().encode(), app.state.live
        )
        app.state.sessions = PostgresSessionStore(
            app.state.db,
            keys=app.state.keys,
            audit=app.state.audit,
            ttl_minutes=policy.limits.session_ttl_minutes,
        )
        yield
        if app.state.db is not None:
            await app.state.audit.drain()  # write any queued audit events before closing
        await close_pool(app.state.db)

    app = FastAPI(
        title=SIMULATED_LABEL,
        description="Control layer and mock core banking for AU Saathi. Synthetic data only.",
        version="0.3.0",
        lifespan=lifespan,
    )
    for module in (health, tools, session, console, demo, try_call):
        app.include_router(module.router)
    app.include_router(console.login_router)
    _mount_console(app)
    return app


CONSOLE_DIST = Path(__file__).resolve().parents[3] / "console" / "dist"


def _mount_console(app: FastAPI) -> None:
    """The console front end, built with `npm run build` in services/console. The page itself
    is public; every API it calls checks console access."""
    if not (CONSOLE_DIST / "index.html").exists():
        log.warning("Console not built; run `uv run poe console-build`")
        return
    app.mount("/app", StaticFiles(directory=CONSOLE_DIST, html=True), name="console")

    @app.get("/", include_in_schema=False)
    async def _root() -> RedirectResponse:
        return RedirectResponse("/app/")


app = create_app()
