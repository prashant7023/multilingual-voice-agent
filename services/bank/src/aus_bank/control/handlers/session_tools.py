"""Transfer to a human, and ending the call."""

import json
import uuid
from typing import Any

from aus_bank.control import phrases
from aus_bank.control.context import ToolContext
from aus_bank.control.masking import mask_text
from aus_bank.control.registry import tool
from aus_bank.telephony.routing import desk_number
from aus_shared.banking import Department, TransferReason
from aus_shared.envelope import ReasonCode, ResultStatus, ToolResult
from aus_shared.events import Actor, Disposition, EventType
from aus_shared.tools import ToolName

DEPARTMENT_NAMES = {
    Department.CARDS_AND_FRAUD: ("cards and fraud", "cards और fraud"),
    Department.GRIEVANCE: ("grievance", "grievance"),
    Department.LOANS: ("loans", "loans"),
    Department.WEALTH: ("wealth", "wealth"),
    Department.ACCOUNTS: ("accounts", "accounts"),
    Department.GENERAL: ("customer care", "customer care"),
}


@tool(ToolName.TRANSFER_TO_HUMAN)
async def transfer_to_human(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: department, reason_code, summary. Stores the context packet the human sees, then
    marks the call for transfer. The phone line itself is moved in Phase 5."""
    # No silent defaults: a transfer to the wrong desk is worse than a quick retry.
    missing = [k for k in ("department", "reason_code", "summary") if not args.get(k)]
    if missing:
        return ToolResult.refused(
            ResultStatus.DENIED,
            ReasonCode.INVALID_REQUEST,
            data={"missing": missing, "departments": [d.value for d in Department]},
        )
    try:
        department = Department(args["department"])
        reason = TransferReason(args["reason_code"])
    except ValueError:
        return ToolResult.refused(
            ResultStatus.DENIED,
            ReasonCode.INVALID_REQUEST,
            data={
                "departments": [d.value for d in Department],
                "reason_codes": [r.value for r in TransferReason],
            },
        )
    s = ctx.session
    async with ctx.db.acquire() as conn:
        actions = await conn.fetch(
            "SELECT action, card_kind, result->>'status' AS status, result->>'reference' AS ref"
            " FROM control.pending_actions WHERE call_id = $1 AND used_at IS NOT NULL"
            " ORDER BY created_at",
            s.call_id,
        )
        packet = {
            "verified": s.auth_level >= 2,
            "auth_level": int(s.auth_level),
            "auth_method": s.auth_method,
            "department": department.value,
            "reason": reason.value,
            "summary": mask_text(str(args.get("summary") or ""))[:600],
            "language": ctx.evidence.detected_language or s.reply_language,
            "actions_taken": [dict(a) for a in actions],
            "customer_first_name": s.first_name,
        }
        handoff_id = uuid.uuid4()
        await conn.execute(
            "INSERT INTO control.handoffs (handoff_id, call_id, department, reason, packet)"
            " VALUES ($1, $2, $3, $4, $5::jsonb)",
            handoff_id,
            s.call_id,
            department.value,
            reason.value,
            json.dumps(packet),
        )
        await conn.execute(
            "UPDATE audit.interactions SET escalation = $2::jsonb WHERE interaction_id = $1",
            s.interaction_id,
            json.dumps(
                {
                    "department": department.value,
                    "reason": reason.value,
                    "handoff_id": str(handoff_id),
                }
            ),
        )
    await ctx.audit.write_many(
        s.interaction_id,
        [
            {
                "actor": Actor.AGENT,
                "type": EventType.ESCALATION_TRIGGERED,
                "tool": ToolName.TRANSFER_TO_HUMAN,
                "reason": reason.value,
                "auth_level": int(s.auth_level),
            },
            {
                "actor": Actor.CONTROL,
                "type": EventType.TRANSFER_STARTED,
                "result_summary": {"department": department.value, "handoff_id": str(handoff_id)},
            },
        ],
    )
    s.disposition = Disposition.TRANSFERRED.value
    await ctx.sessions.save(s, "disposition")
    en, hi = DEPARTMENT_NAMES[department]
    say = (
        f"मैं आपको {hi} team से जोड़ रही हूँ। उन्हें आपकी बात पहले से पता होगी, आपको दोहराना नहीं पड़ेगा।"
        if ctx.hindi
        else f"I'm connecting you to our {en} team. They'll have the details, so you won't "
        "need to repeat yourself."
    )
    return ToolResult.ok(
        {
            "handoff_id": str(handoff_id),
            "department": department.value,
            "desk_available": desk_number(ctx.settings, department) is not None,
            "transfer_pending": True,  # the agent moves the phone line after speaking `say`
        },
        say=say,
    )


@tool(ToolName.END_CALL)
async def end_call(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: disposition. Recorded now; the agent speaks the closing line and hangs up."""
    try:
        disposition = Disposition(args.get("disposition", "answered"))
    except ValueError:
        return ToolResult.refused(ResultStatus.DENIED, ReasonCode.INVALID_REQUEST)
    s = ctx.session
    if s.disposition != Disposition.TRANSFERRED.value:
        s.disposition = disposition.value
        await ctx.sessions.save(s, "disposition")
    return ToolResult.ok(
        {"disposition": s.disposition, "hang_up": True}, say=phrases.goodbye(ctx.hindi)
    )
