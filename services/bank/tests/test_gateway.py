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


async def test_handler_failure_is_unavailable_and_audited_both_sides(sessions, audit, settings):
    # No database in a unit test, so the handler fails: the agent must hear "unavailable".
    result = await _call(ToolName.GET_ACCOUNT_BALANCE, "call-verified", sessions, audit, settings)
    assert result.status is ResultStatus.UNAVAILABLE
    assert result.reason is ReasonCode.BANK_ERROR
    assert audit.types() == [
        EventType.TOOL_REQUESTED,
        EventType.POLICY_DECIDED,
        EventType.ERROR,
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


async def test_audit_masks_full_numbers_but_keeps_last4(sessions, audit, settings):
    await _call(
        ToolName.GET_ACCOUNT_BALANCE,
        "call-verified",
        sessions,
        audit,
        settings,
        account_hint="2201234567892752 or 4821",
    )
    assert audit.events[0]["args_masked"] == {"account_hint": "XXXXXXXXXXXX2752 or 4821"}


async def test_audit_never_stores_verification_answers(sessions, audit, settings):
    await _call(
        ToolName.SUBMIT_VERIFICATION, "call-anon", sessions, audit, settings,
        factor="dob", value="23041987",
    )  # fmt: skip
    assert audit.events[0]["args_masked"] == {"factor": "dob", "value": "[redacted]"}


async def test_unknown_call_is_rejected(sessions, audit, settings):
    with pytest.raises(UnknownCall):
        await _call(ToolName.GET_RATE, "no-such-call", sessions, audit, settings)


async def test_end_call_gives_the_server_goodbye(sessions, audit, settings):
    result = await _call(
        ToolName.END_CALL, "call-anon", sessions, audit, settings, disposition="answered"
    )
    assert result.status is ResultStatus.OK
    assert result.data["hang_up"] is True
    assert "Goodbye" in result.say or "धन्यवाद" in result.say
