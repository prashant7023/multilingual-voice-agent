"""Session lifecycle and keypad input, called by the agent's telephony code (not the LLM)."""

from fastapi import APIRouter, Depends, HTTPException, status

from aus_bank.api.deps import SessionsDep, require_agent_token
from aus_shared.api import (
    KeypadRequest,
    KeypadResponse,
    SessionEndRequest,
    SessionStartRequest,
    SessionStartResponse,
)

router = APIRouter(prefix="/session", tags=["session"], dependencies=[Depends(require_agent_token)])


def _not_yet(exc: NotImplementedError) -> HTTPException:
    return HTTPException(status.HTTP_501_NOT_IMPLEMENTED, str(exc) or "not implemented")


@router.post("/start", response_model=SessionStartResponse)
async def start(body: SessionStartRequest, sessions: SessionsDep) -> SessionStartResponse:
    try:
        return await sessions.start(body)  # type: ignore[attr-defined]
    except NotImplementedError as exc:
        raise _not_yet(exc) from None


@router.post("/end", status_code=status.HTTP_204_NO_CONTENT)
async def end(body: SessionEndRequest, sessions: SessionsDep) -> None:
    try:
        await sessions.end(body)  # type: ignore[attr-defined]
    except NotImplementedError as exc:
        raise _not_yet(exc) from None


@router.post("/keypad", response_model=KeypadResponse)
async def keypad(body: KeypadRequest) -> KeypadResponse:
    """Verification digits and one-time codes. Never logged, never passed to the LLM. Phase 3."""
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Phase 3")
