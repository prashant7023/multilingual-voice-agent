"""Two-step card actions: prepare (server-written read-back) then confirm.

- a pending action is tied to one call, one customer, one card and one action; it expires
  and works once (a retried confirm returns the stored result)
- confirm executes only on a clear yes, decided in code from the caller's own words or a
  keypad press, after the read-back finished playing
- the policy level is checked again at confirm time
- the card row is locked while it changes; state is re-checked under the lock
- the outcome sentence is written from the bank's reply; a failure is reported as a failure
- every status change posts a simulated SMS
"""

import json
import secrets
import uuid
from datetime import UTC, datetime
from typing import Any

from aus_bank.control import phrases
from aus_bank.control.confirmation import Reply, classify_reply
from aus_bank.control.context import ToolContext
from aus_bank.control.resolve import Candidate, resolve
from aus_bank.core import repository as repo
from aus_shared.auth import AuthLevel
from aus_shared.banking import CardAction, CardChannel, CardKind, CardStatus
from aus_shared.envelope import ReasonCode, ResultStatus, ToolResult
from aus_shared.events import Actor, EventType
from aus_shared.tools import ToolName

CHANNEL_COLUMN = {CardChannel.ECOM: "ecom_on", CardChannel.POS: "pos_on", CardChannel.ATM: "atm_on"}


def _invalid(say: str | None = None) -> ToolResult:
    return ToolResult.refused(ResultStatus.DENIED, ReasonCode.INVALID_REQUEST, say=say)


def check_state(action: CardAction, kind: CardKind, card: dict, channel: CardChannel | None):
    """Return a refusal if the action cannot or need not run on this card, else None."""
    status = CardStatus(card["status"])
    if status is CardStatus.PERM_BLOCKED:
        return ToolResult.refused(ResultStatus.DENIED, ReasonCode.CARD_PERMANENTLY_BLOCKED)
    if action.needs_channel and kind is not CardKind.DEBIT:
        return ToolResult.refused(ResultStatus.DENIED, ReasonCode.NOT_SUPPORTED)
    already = {
        CardAction.BLOCK_TEMPORARY: status is CardStatus.TEMP_BLOCKED,
        CardAction.BLOCK_PERMANENT: False,
        CardAction.UNBLOCK: status is CardStatus.ACTIVE,
        CardAction.CHANNEL_OFF: channel is not None and not card.get(CHANNEL_COLUMN[channel]),
        CardAction.CHANNEL_ON: channel is not None and bool(card.get(CHANNEL_COLUMN[channel])),
    }[action]
    if already:
        return ToolResult.refused(ResultStatus.OK, ReasonCode.ALREADY_DONE)
    if action is CardAction.CHANNEL_ON and status is not CardStatus.ACTIVE:
        return ToolResult.refused(ResultStatus.DENIED, ReasonCode.CARD_BLOCKED)
    return None


def new_state(action: CardAction, channel: CardChannel | None) -> dict[str, Any]:
    return {
        CardAction.BLOCK_TEMPORARY: {"status": CardStatus.TEMP_BLOCKED.value},
        CardAction.BLOCK_PERMANENT: {"status": CardStatus.PERM_BLOCKED.value},
        CardAction.UNBLOCK: {"status": CardStatus.ACTIVE.value},
        CardAction.CHANNEL_OFF: {CHANNEL_COLUMN[channel]: False} if channel else {},
        CardAction.CHANNEL_ON: {CHANNEL_COLUMN[channel]: True} if channel else {},
    }[action]


def reference_number() -> str:
    return f"AUC{datetime.now(UTC):%y%m%d}{secrets.randbelow(10**6):06d}"


async def _card_candidates(ctx: ToolContext, conn) -> list[Candidate]:
    cif = ctx.session.cif_id
    debit = await repo.list_debit_cards(conn, cif)
    credit = await repo.list_credit_cards(conn, cif)
    return [Candidate("debit", c["card_id"], c["last4"], c["card_type"], c) for c in debit] + [
        Candidate("credit", c["card_id"], c["last4"], c["card_type"], c) for c in credit
    ]


async def prepare(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    try:
        action = CardAction(args.get("action", ""))
        channel = CardChannel(args["channel"]) if args.get("channel") else None
    except ValueError:
        return _invalid()
    if action.needs_channel and channel is None:
        return ToolResult(
            status=ResultStatus.NEEDS_CLARIFICATION,
            reason=ReasonCode.AMBIGUOUS,
            options=["online payments", "shop (POS) payments", "ATM withdrawals"],
        )

    s = ctx.session
    async with ctx.db.acquire() as conn:
        candidates = await _card_candidates(ctx, conn)
        if action.needs_channel:  # channel controls exist on debit cards only
            candidates = [c for c in candidates if c.kind == "debit"]
        matches = resolve(candidates, args.get("card_hint"))
        if not matches:
            return ToolResult(status=ResultStatus.NOT_FOUND, data={"product": "card"})
        if len(matches) > 1:
            # Only one card the action can apply to (say, the one blocked card for "unblock"):
            # that is the one meant, so don't make the caller choose.
            applicable = [
                c for c in matches if check_state(action, CardKind(c.kind), c.row, channel) is None
            ]
            if len(applicable) == 1:
                matches = applicable
        if len(matches) > 1:
            return ToolResult(
                status=ResultStatus.NEEDS_CLARIFICATION,
                reason=ReasonCode.AMBIGUOUS,
                options=[c.option() for c in matches],
                facts=[c.last4 for c in matches],
            )
        card = matches[0]
        kind = CardKind(card.kind)
        refusal = check_state(action, kind, card.row, channel)
        if refusal:
            refusal.data = {"card": card.option(), "status": card.row["status"]}
            refusal.facts = [card.last4]
            return refusal

        pending_id = uuid.uuid4()
        text = phrases.readback(ctx.hindi, action, kind, card.last4, channel)
        ttl = ctx.policy.limits.pending_action_ttl_seconds
        await conn.execute(
            "INSERT INTO control.pending_actions (pending_id, call_id, cif_id, card_kind, card_id,"
            " action, channel, readback_text, expires_at)"
            " VALUES ($1, $2, $3, $4, $5, $6, $7, $8, now() + make_interval(secs => $9))",
            pending_id,
            s.call_id,
            s.cif_id,
            kind.value,
            card.key,
            action.value,
            channel and channel.value,
            text,
            float(ttl),
        )
    await ctx.audit.write(
        s.interaction_id,
        actor=Actor.CONTROL,
        type=EventType.ACTION_PREPARED,
        tool=ToolName.PREPARE_CARD_ACTION,
        auth_level=int(s.auth_level),
        result_summary={
            "action": action.value,
            "card_kind": kind.value,
            "last4": card.last4,
            "channel": channel and channel.value,
            "expires_in_s": ttl,
        },
    )
    return ToolResult.ok(
        {
            "pending_id": str(pending_id),
            "card": card.option(),
            "action": action.value,
            "irreversible": action is CardAction.BLOCK_PERMANENT,
            "speak_readback_exactly": True,
        },
        facts=[card.last4],
        say=text,
    )


async def confirm(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    s = ctx.session
    try:
        pending_id: uuid.UUID | None = uuid.UUID(str(args.get("pending_id", "")))
    except ValueError:
        pending_id = None

    async with ctx.db.acquire() as conn, conn.transaction():
        p = None
        if pending_id:
            p = await conn.fetchrow(
                "SELECT * FROM control.pending_actions WHERE pending_id = $1 AND call_id = $2"
                " FOR UPDATE",
                pending_id,
                s.call_id,
            )
        if p is None:
            # A missing or mistyped ID means this call's latest pending action: it is bound to
            # this call, and the read-back the caller heard was for it.
            p = await conn.fetchrow(
                "SELECT * FROM control.pending_actions WHERE call_id = $1 AND used_at IS NULL"
                " ORDER BY created_at DESC LIMIT 1 FOR UPDATE",
                s.call_id,
            )
        if p is not None:
            pending_id = p["pending_id"]
        if p is None or p["cif_id"] != s.cif_id:
            return ToolResult.refused(ResultStatus.DENIED, ReasonCode.PENDING_UNKNOWN)
        if p["used_at"] is not None:  # idempotent: the same result again
            return ToolResult.model_validate(json.loads(p["result"]))
        if p["expires_at"] <= datetime.now(UTC):
            return ToolResult.refused(ResultStatus.NOT_CONFIRMED, ReasonCode.PENDING_EXPIRED)

        action = CardAction(p["action"])
        kind = CardKind(p["card_kind"])
        channel = CardChannel(p["channel"]) if p["channel"] else None
        needed = ctx.policy.required_level(ToolName.PREPARE_CARD_ACTION, {"action": action.value})
        if s.auth_level < needed:
            status = (
                ResultStatus.NEEDS_STEP_UP
                if needed is AuthLevel.L3_STEP_UP
                else (ResultStatus.NEEDS_VERIFICATION)
            )
            return ToolResult.refused(status, ReasonCode.STEP_UP_REQUIRED)

        if not ctx.evidence.readback_completed:
            return ToolResult.refused(
                ResultStatus.NOT_CONFIRMED,
                ReasonCode.READBACK_INCOMPLETE,
                say=phrases.readback_incomplete(ctx.hindi),
            )
        reply = classify_reply(ctx.evidence)
        method = "keypad" if ctx.evidence.keypad_digit in ("1", "2") else "spoken"
        await ctx.audit.write(
            s.interaction_id,
            actor=Actor.CALLER,
            type=EventType.CONFIRMATION_RECEIVED,
            tool=ToolName.CONFIRM_CARD_ACTION,
            auth_level=int(s.auth_level),
            result_summary={"reply": reply.value, "method": method, "action": action.value},
        )
        if reply is Reply.UNCLEAR:
            return ToolResult.refused(
                ResultStatus.NOT_CONFIRMED,
                ReasonCode.UNCLEAR_REPLY,
                say=phrases.unclear_reply(ctx.hindi),
            )
        if reply is Reply.NO:
            result = ToolResult.refused(
                ResultStatus.NOT_CONFIRMED,
                ReasonCode.CALLER_DECLINED,
                say=phrases.declined(ctx.hindi),
            )
            await _close(conn, pending_id, result)
            return result

        # Clear yes: re-check the card under a row lock, then change it.
        card = await repo.lock_card(conn, s.cif_id, kind.value, p["card_id"])
        if card is None:
            return ToolResult.refused(ResultStatus.DENIED, ReasonCode.PENDING_UNKNOWN)
        refusal = check_state(action, kind, card, channel)
        if refusal:
            await _close(conn, pending_id, refusal)
            return refusal
        try:
            await repo.set_card_state(
                conn, s.cif_id, kind.value, p["card_id"], **new_state(action, channel)
            )
        except Exception as exc:
            await ctx.audit.write(
                s.interaction_id,
                actor=Actor.BANK,
                type=EventType.ACTION_FAILED,
                tool=ToolName.CONFIRM_CARD_ACTION,
                error=type(exc).__name__,
            )
            raise
        reference = reference_number()
        await repo.add_notification(
            conn,
            s.cif_id,
            s.call_id,
            "card_status",
            phrases.sms_body(action, kind, card["last4"], channel, reference),
        )
        result = ToolResult.ok(
            {
                "done": True,
                "action": action.value,
                "card": f"{kind.value} card ending {' '.join(card['last4'])}",
                "reference": reference,
            },
            facts=[card["last4"], reference],
            say=phrases.outcome(ctx.hindi, action, kind, card["last4"], channel, reference),
            reference=reference,
        )
        await _close(conn, pending_id, result)

    await ctx.audit.write(
        s.interaction_id,
        actor=Actor.BANK,
        type=EventType.ACTION_EXECUTED,
        tool=ToolName.CONFIRM_CARD_ACTION,
        auth_level=int(s.auth_level),
        result_summary={
            "action": action.value,
            "card_kind": kind.value,
            "last4": card["last4"],
            "channel": channel and channel.value,
            "reference": reference,
        },
    )
    return result


async def _close(conn, pending_id: uuid.UUID, result: ToolResult) -> None:
    await conn.execute(
        "UPDATE control.pending_actions SET used_at = now(), result = $2::jsonb"
        " WHERE pending_id = $1",
        pending_id,
        result.model_dump_json(),
    )
