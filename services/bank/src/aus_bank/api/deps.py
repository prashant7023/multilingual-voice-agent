"""Shared route dependencies."""

import hmac
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, Request, status

from aus_bank.audit.writer import AuditWriter
from aus_bank.config import BankSettings, get_settings
from aus_bank.control.policy import Policy, get_policy
from aus_bank.live import LiveBus


def require_agent_token(
    authorization: Annotated[str | None, Header()] = None,
    settings: BankSettings = Depends(get_settings),
) -> None:
    """The agent service authenticates with a shared secret. No token configured = no access."""
    expected = settings.agent_service_token.get_secret_value()
    supplied = (authorization or "").removeprefix("Bearer ").strip()
    if not expected or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid service token")


_LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}
CONSOLE_COOKIE = "aus_console"


def require_console_access(
    request: Request,
    x_console_password: Annotated[str | None, Header()] = None,
    settings: BankSettings = Depends(get_settings),
) -> None:
    """Console and demo routes. With no password configured they answer only on localhost,
    so an ngrok tunnel never exposes fault injection or customer bindings. The password comes
    in a header, or in the cookie POST /console/login sets (the browser's live feed cannot
    send headers). CONSOLE_OPEN turns the check off for everyone: the hackathon site, where
    judges open the console without a password and all data is synthetic."""
    if settings.console_open:
        return
    expected = settings.console_password.get_secret_value()
    if expected:
        supplied = x_console_password or request.cookies.get(CONSOLE_COOKIE) or ""
        if not hmac.compare_digest(supplied, expected):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "console password required")
        return
    client = request.client.host if request.client else ""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded or client not in _LOCAL_HOSTS:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "set CONSOLE_PASSWORD for remote access")


def get_sessions(request: Request) -> Any:
    return request.app.state.sessions


def get_audit(request: Request) -> AuditWriter:
    return request.app.state.audit


def get_db(request: Request):
    return request.app.state.db


def get_knowledge(request: Request):
    return request.app.state.knowledge


def get_keys(request: Request):
    return request.app.state.keys


def get_live(request: Request) -> LiveBus:
    bus = getattr(request.app.state, "live", None)
    if bus is None:
        bus = request.app.state.live = LiveBus()
    return bus


PolicyDep = Annotated[Policy, Depends(get_policy)]
SettingsDep = Annotated[BankSettings, Depends(get_settings)]
SessionsDep = Annotated[Any, Depends(get_sessions)]
AuditDep = Annotated[AuditWriter, Depends(get_audit)]
DbDep = Annotated[Any, Depends(get_db)]
KnowledgeDep = Annotated[Any, Depends(get_knowledge)]
KeysDep = Annotated[Any, Depends(get_keys)]
LiveDep = Annotated[LiveBus, Depends(get_live)]
