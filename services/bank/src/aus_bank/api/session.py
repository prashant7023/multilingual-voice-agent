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
    KeypadRequest,
    KeypadResponse,
    SessionEndRequest,
    SessionStartRequest,
    SessionStartResponse,
    TurnEvidence,
)
from aus_shared.envelope import ResultStatus

router = APIRouter(prefix="/session", tags=["session"], dependencies=[Depends(require_agent_token)])


@router.post("/start", response_model=SessionStartResponse)
async def start(body: SessionStartRequest, sessions: SessionsDep) -> SessionStartResponse:
    """The caller number comes from the telephony Answer URL. The response says only whether the
    caller was recognised, never who."""
    return await sessions.start(body)


@router.post("/end", status_code=status.HTTP_204_NO_CONTENT)
async def end(body: SessionEndRequest, sessions: SessionsDep) -> None:
    await sessions.end(body)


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
