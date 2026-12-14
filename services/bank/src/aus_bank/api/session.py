"""Session lifecycle and keypad input, called by the agent's telephony code (not the LLM)."""

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from aus_bank.api.deps import (
    AuditDep,
    DbDep,
    KeysDep,
    KnowledgeDep,
    LiveDep,
    PolicyDep,
    SessionsDep,
    SettingsDep,
    require_agent_token,
)
from aus_bank.control import phrases, verification
from aus_bank.control.gateway import build_context
from aus_bank.control.masking import mask_text
from aus_bank.telephony import plivo
from aus_bank.telephony.routing import desk_number
from aus_bank.web_calls import desk as web_calls
from aus_shared.api import (
    AgentEventRequest,
    DialResultRequest,
    KeypadRequest,
    KeypadResponse,
    SessionEndRequest,
    SessionStartRequest,
    SessionStartResponse,
    TransferLineRequest,
    TransferLineResponse,
    TransferTarget,
    TurnEvidence,
    TurnRequest,
    WebClaimRequest,
)
from aus_shared.banking import Department
from aus_shared.envelope import ResultStatus
from aus_shared.events import Actor, CallChannel, EventType

router = APIRouter(prefix="/session", tags=["session"], dependencies=[Depends(require_agent_token)])


@router.post("/start", response_model=SessionStartResponse)
async def start(body: SessionStartRequest, sessions: SessionsDep) -> SessionStartResponse:
    """The caller number comes from the telephony Answer URL. The response says only whether the
    caller was recognised, never who."""
    return await sessions.start(body)


@router.post("/web-claim", status_code=status.HTTP_204_NO_CONTENT)
async def web_claim(body: WebClaimRequest) -> None:
    """A browser opened the agent's audio socket with a demo page ticket. Valid once, within a
    minute of issue; the session that follows is recognised from the ticket."""
    if not web_calls.claim(body.call_id, body.token):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "no such ticket, or already used")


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


@router.post("/turn", status_code=status.HTTP_204_NO_CONTENT)
async def turn(body: TurnRequest, sessions: SessionsDep, db: DbDep, live: LiveDep) -> None:
    """A transcript line for the console. Caller text is masked again here (defence in depth:
    no run of 5 or more digits is stored)."""
    session = await sessions.get(body.call_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no live session for this call")
    text = mask_text(body.text) if body.speaker == "caller" else body.text
    stage = json.dumps(body.stage_ms) if body.stage_ms else None
    async with db.acquire() as conn:
        row = await conn.fetchrow(
            "INSERT INTO audit.turns (interaction_id, seq, speaker, text_redacted, language,"
            " stage_ms) SELECT $1, coalesce(max(seq), 0) + 1, $2, $3, $4, $5::jsonb"
            " FROM audit.turns WHERE interaction_id = $1 RETURNING seq, ts",
            session.interaction_id, body.speaker, text, body.language, stage,
        )  # fmt: skip
    live.publish({"kind": "turn", "interaction_id": session.interaction_id, "seq": row["seq"],
                  "ts": row["ts"].isoformat(), "speaker": body.speaker, "text": text,
                  "language": body.language, "stage_ms": body.stage_ms})  # fmt: skip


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


# --- moving the phone line to a person ----------------------------------------------------


@router.post("/transfer", response_model=TransferLineResponse, response_model_exclude_none=True)
async def transfer_line(
    body: TransferLineRequest,
    sessions: SessionsDep,
    settings: SettingsDep,
    db: DbDep,
    audit: AuditDep,
) -> TransferLineResponse:
    """Called once the caller has heard 'connecting you'. Asks the provider to move the call
    to the desk for the handoff `transfer_to_human` saved. If that cannot happen, the caller
    hears a server sentence and the handoff becomes a callback."""
    session = await sessions.get(body.call_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no live session for this call")
    async with db.acquire() as conn:
        handoff = await conn.fetchrow(
            "SELECT handoff_id, department FROM control.handoffs"
            " WHERE call_id = $1 AND status = 'ringing' ORDER BY created_at DESC LIMIT 1",
            body.call_id,
        )
    if handoff is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "no transfer was requested on this call")
    department = handoff["department"]
    hindi = (body.language or session.reply_language or "").lower().startswith("hi")
    if session.channel == CallChannel.BROWSER.value:
        # The demo page: no phone line to move. The handoff waits on the desk as a callback.
        await audit.write(
            session.interaction_id,
            actor=Actor.CONTROL,
            type=EventType.TRANSFER_STARTED,
            auth_level=int(session.auth_level),
            result_summary={"stage": "desk_callback", "department": department},
        )
        async with db.acquire() as conn:
            await conn.execute(
                "UPDATE control.handoffs SET status = 'callback' WHERE handoff_id = $1",
                handoff["handoff_id"],
            )
        return TransferLineResponse(moved=False, say=phrases.browser_handoff(hindi))
    token = settings.plivo_auth_token.get_secret_value()
    base = settings.public_base_url.rstrip("/")
    problem = None
    if not desk_number(settings, Department(department)):
        problem = "no_desk_number"
    elif not (settings.plivo_auth_id and token):
        problem = "no_provider_credentials"
    elif not base.startswith("https://"):
        problem = "no_public_url"
    if problem is None:
        await audit.write(
            session.interaction_id,
            actor=Actor.CONTROL,
            type=EventType.TRANSFER_STARTED,
            auth_level=int(session.auth_level),
            result_summary={"stage": "dialling_desk", "department": department},
        )
        try:
            await plivo.transfer_call(
                settings.plivo_auth_id,
                token,
                body.call_id,
                f"{base}/plivo/transfer?handoff={handoff['handoff_id']}",
            )
            return TransferLineResponse(moved=True)
        except plivo.TransferFailed as e:
            problem = f"provider_refused ({e})"
    await audit.write(
        session.interaction_id,
        actor=Actor.CONTROL,
        type=EventType.ERROR,
        auth_level=int(session.auth_level),
        result_summary={"stage": "transfer", "problem": problem, "department": department},
    )
    async with db.acquire() as conn:
        await conn.execute(
            "UPDATE control.handoffs SET status = 'callback' WHERE handoff_id = $1",
            handoff["handoff_id"],
        )
    return TransferLineResponse(moved=False, say=phrases.desk_unreachable(hindi))


@router.get("/transfer-target", response_model=TransferTarget)
async def transfer_target(
    handoff_id: str, call_id: str, settings: SettingsDep, db: DbDep
) -> TransferTarget:
    """For the provider's webhook only: the desk to ring for this handoff. The call may have
    left the agent already, so this does not need a live session."""
    try:
        hid = uuid.UUID(handoff_id)
    except ValueError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such handoff") from None
    async with db.acquire() as conn:
        department = await conn.fetchval(
            "SELECT department FROM control.handoffs WHERE handoff_id = $1 AND call_id = $2",
            hid,
            call_id,
        )
    number = desk_number(settings, Department(department)) if department else None
    caller_id = settings.plivo_transfer_caller_id or settings.plivo_inbound_number
    if not (number and caller_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no desk for this handoff")
    return TransferTarget(desk_number=number, caller_id=caller_id)


@router.post("/transfer-result", status_code=status.HTTP_204_NO_CONTENT)
async def transfer_result(body: DialResultRequest, db: DbDep) -> None:
    """The desk answered (`completed`) or did not (busy, no-answer, failed, timeout)."""
    try:
        hid = uuid.UUID(body.handoff_id)
    except ValueError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such handoff") from None
    answered = body.dial_status.lower() == "completed"
    async with db.acquire() as conn:
        await conn.execute(
            "UPDATE control.handoffs SET status = $3,"
            " accepted_at = CASE WHEN $3 = 'accepted' THEN now() ELSE accepted_at END"
            " WHERE handoff_id = $1 AND call_id = $2",
            hid,
            body.call_id,
            "accepted" if answered else "failed",
        )
