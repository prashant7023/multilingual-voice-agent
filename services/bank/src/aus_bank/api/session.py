"""Session lifecycle and keypad input, called by the agent's telephony code (not the LLM)."""

from fastapi import APIRouter, Depends, HTTPException, status

from aus_bank.api.deps import (
    AuditDep,
    DbDep,
    KeysDep,
    KnowledgeDep,
    PolicyDep,
    SessionsDep,
    SettingsDep,
    require_agent_token,
)
from aus_bank.control import verification
from aus_bank.control.gateway import build_context
from aus_shared.api import (
    AgentEventRequest,
    KeypadRequest,
    KeypadResponse,
    SessionEndRequest,
    SessionStartRequest,
    SessionStartResponse,
    TurnEvidence,
)
from aus_shared.envelope import ResultStatus
from aus_shared.events import Actor, EventType

router = APIRouter(prefix="/session", tags=["session"], dependencies=[Depends(require_agent_token)])


@router.post("/start", response_model=SessionStartResponse)
async def start(body: SessionStartRequest, sessions: SessionsDep) -> SessionStartResponse:
    """The caller number comes from the telephony Answer URL. The response says only whether the
    caller was recognised, never who."""
    return await sessions.start(body)


@router.post("/end", status_code=status.HTTP_204_NO_CONTENT)
async def end(body: SessionEndRequest, sessions: SessionsDep) -> None:
    await sessions.end(body)


@router.post("/event", status_code=status.HTTP_204_NO_CONTENT)
async def agent_event(body: AgentEventRequest, sessions: SessionsDep, audit: AuditDep) -> None:
    """Record a safety event from the agent (a blocked sentence, a redacted secret, a language
    switch). Only the kind of problem is stored, never the text."""
    session = await sessions.get(body.call_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no live session for this call")
    allowed_keys = {"reasons", "count", "kinds", "language", "from", "to"}
    event = {
        "actor": Actor.AGENT,
        "type": EventType(body.type),
        "auth_level": int(session.auth_level),
        "result_summary": {k: v for k, v in body.summary.items() if k in allowed_keys},
    }
    if hasattr(audit, "write_later"):
        audit.write_later(session.interaction_id, **event)
    else:
        await audit.write(session.interaction_id, **event)


@router.post("/keypad", response_model=KeypadResponse)
async def keypad(
    body: KeypadRequest,
    sessions: SessionsDep,
    policy: PolicyDep,
    audit: AuditDep,
    settings: SettingsDep,
    db: DbDep,
    knowledge: KnowledgeDep,
    keys: KeysDep,
) -> KeypadResponse:
    """Verification digits and one-time codes. Never logged, never passed to the LLM."""
    session = await sessions.get(body.call_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no live session for this call")
    if session.awaiting is None:
        # A recognised caller who types a date of birth or card ending before being asked is
        # verifying: treat it as the start of verification rather than ignoring it.
        if session.recognised and session.auth_level < 2 and len(body.digits.strip("#")) in (4, 8):
            session.awaiting = "verification"
            await sessions.save(session, "awaiting")
        else:
            return KeypadResponse(accepted=False, auth_level=int(session.auth_level))
    ctx = build_context(
        session, TurnEvidence(), policy=policy, audit=audit, settings=settings,
        sessions=sessions, db=db, knowledge=knowledge, keys=keys,
    )  # fmt: skip
    result = await verification.keypad(ctx, body.digits)
    return KeypadResponse(
        accepted=result.status is ResultStatus.OK,
        status=result.reason.value if result.reason else result.status.value,
        say=result.say,
        auth_level=int(session.auth_level),
    )
