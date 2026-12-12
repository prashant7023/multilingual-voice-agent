"""The tool gateway: the single path every tool call takes.

    load session -> audit (requested + decided, one round trip) -> policy -> handler
      -> audit (result)

Failures never turn into success: a timeout or exception becomes `unavailable`, and the
agent is told to claim nothing. See docs/design/control-layer.md.
"""

import asyncio
import logging
import time
from typing import Any

from aus_bank import faults
from aus_bank.audit.writer import AuditWriter
from aus_bank.config import BankSettings
from aus_bank.control.context import Session, ToolContext
from aus_bank.control.masking import mask_args
from aus_bank.control.policy import Policy
from aus_bank.control.registry import get_handler
from aus_shared.api import ToolCallRequest, TurnEvidence
from aus_shared.auth import AuthLevel
from aus_shared.envelope import ReasonCode, ResultStatus, ToolResult
from aus_shared.events import Actor, Decision, EventType
from aus_shared.tools import ToolName

log = logging.getLogger(__name__)


class UnknownCall(Exception):
    """The call ID has no live session."""


def build_context(
    session: Session,
    evidence: TurnEvidence,
    *,
    policy: Policy,
    audit: AuditWriter,
    settings: BankSettings,
    sessions: Any = None,
    db: Any = None,
    knowledge: Any = None,
    keys: Any = None,
) -> ToolContext:
    return ToolContext(
        session=session, evidence=evidence, policy=policy, settings=settings, audit=audit,
        db=db, sessions=sessions, knowledge=knowledge, keys=keys,
    )  # fmt: skip


async def handle_tool_call(
    name: ToolName,
    request: ToolCallRequest,
    *,
    sessions: Any,
    policy: Policy,
    audit: AuditWriter,
    settings: BankSettings,
    db: Any = None,
    knowledge: Any = None,
    keys: Any = None,
) -> ToolResult:
    session = await sessions.get(request.call_id)
    if session is None:
        raise UnknownCall(request.call_id)

    args = request.args
    level = AuthLevel(session.auth_level)
    decision = policy.decide(name, args, level)
    # Written before anything runs, in one round trip.
    await audit.write_many(
        session.interaction_id,
        [
            {"actor": Actor.AGENT, "type": EventType.TOOL_REQUESTED, "tool": name,
             "args_masked": mask_args(args), "auth_level": int(level)},
            {"actor": Actor.CONTROL, "type": EventType.POLICY_DECIDED, "tool": name,
             "decision": decision.decision, "reason": decision.reason,
             "auth_level": int(level)},
        ],
    )  # fmt: skip
    if not decision.allowed:
        assert decision.status is not None and decision.reason is not None
        return ToolResult.refused(decision.status, decision.reason)

    lang = request.evidence.detected_language
    if lang and lang != session.reply_language and hasattr(sessions, "save"):
        session.reply_language = lang
        await sessions.save(session, "reply_language")

    ctx = build_context(
        session, request.evidence, policy=policy, audit=audit, settings=settings,
        sessions=sessions, db=db, knowledge=knowledge, keys=keys,
    )  # fmt: skip
    started = time.perf_counter()
    try:
        await faults.before_bank_call(name)
        result = await asyncio.wait_for(
            get_handler(name)(ctx, args), timeout=policy.limits.tool_timeout_seconds
        )
    except NotImplementedError:
        result = ToolResult.refused(ResultStatus.UNAVAILABLE, ReasonCode.NOT_IMPLEMENTED)
    except TimeoutError:
        result = ToolResult.refused(ResultStatus.UNAVAILABLE, ReasonCode.BANK_TIMEOUT)
    except Exception as exc:  # never let a failure look like success
        log.exception("Tool %s failed", name)
        await audit.write(
            session.interaction_id,
            actor=Actor.SYSTEM,
            type=EventType.ERROR,
            tool=name,
            error=type(exc).__name__,
        )
        result = ToolResult.refused(ResultStatus.UNAVAILABLE, ReasonCode.BANK_ERROR)

    after = {
        "actor": Actor.BANK,
        "type": EventType.BANK_CALLED,
        "tool": name,
        "decision": Decision.ALLOW,
        "reason": result.reason,
        "result_summary": {"status": result.status, "fields": sorted(result.data)},
        "latency_ms": int((time.perf_counter() - started) * 1000),
        "auth_level": int(session.auth_level),
    }
    # Recorded after the fact, so it need not delay the reply (see AuditWriter.write_later).
    write_later = getattr(audit, "write_later", None)
    if write_later:
        write_later(session.interaction_id, **after)
    else:
        await audit.write(session.interaction_id, **after)
    return result
