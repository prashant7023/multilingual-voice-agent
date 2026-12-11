"""The tool gateway: the single path every tool call takes.

    load session -> policy decision -> audit (before) -> handler -> audit (after) -> result

Failures never turn into success: a timeout or exception becomes `unavailable`, and the
agent is told to claim nothing. See docs/design/control-layer.md.
"""

import asyncio
import logging
import time
from typing import Any, Protocol

from aus_bank import faults
from aus_bank.audit.writer import AuditWriter
from aus_bank.config import BankSettings
from aus_bank.control.context import Session, ToolContext
from aus_bank.control.masking import mask_args
from aus_bank.control.policy import Policy
from aus_bank.control.registry import get_handler
from aus_shared.api import ToolCallRequest
from aus_shared.auth import AuthLevel
from aus_shared.envelope import ReasonCode, ResultStatus, ToolResult
from aus_shared.events import Actor, Decision, EventType
from aus_shared.tools import ToolName

log = logging.getLogger(__name__)


class SessionStore(Protocol):
    async def get(self, call_id: str) -> Session | None: ...


class UnknownCall(Exception):
    """The call ID has no live session."""


async def handle_tool_call(
    name: ToolName,
    request: ToolCallRequest,
    *,
    sessions: SessionStore,
    policy: Policy,
    audit: AuditWriter,
    settings: BankSettings,
    db: Any = None,
) -> ToolResult:
    session = await sessions.get(request.call_id)
    if session is None:
        raise UnknownCall(request.call_id)

    args = request.args
    await audit.write(
        session.interaction_id,
        actor=Actor.AGENT,
        type=EventType.TOOL_REQUESTED,
        tool=name,
        args_masked=mask_args(args),
        auth_level=session.auth_level,
    )

    decision = policy.decide(name, args, AuthLevel(session.auth_level))
    await audit.write(
        session.interaction_id,
        actor=Actor.CONTROL,
        type=EventType.POLICY_DECIDED,
        tool=name,
        decision=decision.decision,
        reason=decision.reason,
        auth_level=session.auth_level,
    )
    if not decision.allowed:
        assert decision.status is not None and decision.reason is not None
        return ToolResult.refused(decision.status, decision.reason)

    ctx = ToolContext(
        session=session,
        evidence=request.evidence,
        policy=policy,
        settings=settings,
        audit=audit,
        db=db,
    )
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

    await audit.write(
        session.interaction_id,
        actor=Actor.BANK,
        type=EventType.BANK_CALLED,
        tool=name,
        decision=Decision.ALLOW,
        reason=result.reason,
        result_summary={"status": result.status, "fields": sorted(result.data)},
        latency_ms=int((time.perf_counter() - started) * 1000),
        auth_level=session.auth_level,
    )
    return result
