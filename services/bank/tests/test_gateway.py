import pytest

from aus_bank import faults
from aus_bank.control.gateway import UnknownCall, handle_tool_call
from aus_bank.control.policy import load_policy
from aus_bank.control.registry import registered_tools
from aus_shared.api import ToolCallRequest
from aus_shared.envelope import ReasonCode, ResultStatus
from aus_shared.events import EventType
from aus_shared.tools import ToolName

policy = load_policy()


def test_every_tool_has_a_handler():
    assert registered_tools() == frozenset(ToolName)


async def _call(name, call_id, sessions, audit, settings, **args):
    return await handle_tool_call(
        name,
        ToolCallRequest(call_id=call_id, args=args),
        sessions=sessions,
        policy=policy,
        audit=audit,
        settings=settings,
    )


async def test_unverified_caller_is_refused_and_audited(sessions, audit, settings):
    result = await _call(ToolName.GET_ACCOUNT_BALANCE, "call-anon", sessions, audit, settings)
    assert result.status is ResultStatus.NEEDS_VERIFICATION
    assert result.data == {}
    assert audit.types() == [EventType.TOOL_REQUESTED, EventType.POLICY_DECIDED]


async def test_allowed_call_reaches_handler_and_is_audited_both_sides(sessions, audit, settings):
    # Handlers are stubs in Phase 1, so an allowed call reports NOT_IMPLEMENTED, never success.
    result = await _call(ToolName.GET_ACCOUNT_BALANCE, "call-verified", sessions, audit, settings)
    assert result.status is ResultStatus.UNAVAILABLE
    assert result.reason is ReasonCode.NOT_IMPLEMENTED
    assert audit.types() == [
        EventType.TOOL_REQUESTED,
        EventType.POLICY_DECIDED,
        EventType.BANK_CALLED,
    ]


async def test_injected_bank_error_is_reported_as_unavailable(sessions, audit, settings):
    faults.set_fault(faults.FaultPlan(mode=faults.FaultMode.ERROR, remaining=1))
    try:
        result = await _call(ToolName.GET_LOAN_DETAILS, "call-verified", sessions, audit, settings)
    finally:
        faults.clear_fault()
    assert result.status is ResultStatus.UNAVAILABLE
    assert result.reason is ReasonCode.BANK_ERROR
    assert EventType.ERROR in audit.types()


async def test_audit_never_stores_raw_digits(sessions, audit, settings):
    await _call(
        ToolName.GET_ACCOUNT_BALANCE,
        "call-verified",
        sessions,
        audit,
        settings,
        account_hint="4821",
    )
    assert audit.events[0]["args_masked"] == {"account_hint": "XXXX"}


async def test_unknown_call_is_rejected(sessions, audit, settings):
    with pytest.raises(UnknownCall):
        await _call(ToolName.GET_RATE, "no-such-call", sessions, audit, settings)
