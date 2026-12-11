from aus_shared.api import ToolCallRequest
from aus_shared.banking import ACCOUNT_TO_DEBIT_CARD, AccountType, CardAction
from aus_shared.envelope import ReasonCode, ResultStatus, ToolResult
from aus_shared.tools import PUBLIC_TOOLS, VERIFIED_TOOLS, ToolName


def test_envelope_round_trips_and_is_labelled_simulated():
    result = ToolResult.ok({"balance": "42,350.75"}, facts=["42,350.75"])
    parsed = ToolResult.model_validate_json(result.model_dump_json())
    assert parsed.status is ResultStatus.OK
    assert parsed.simulated is True
    assert parsed.facts == ["42,350.75"]


def test_refusal_carries_reason():
    result = ToolResult.refused(ResultStatus.NEEDS_VERIFICATION, ReasonCode.AUTH_REQUIRED)
    assert result.reason is ReasonCode.AUTH_REQUIRED
    assert result.data == {}


def test_every_tool_is_in_some_stage():
    assert set(ToolName) == PUBLIC_TOOLS | VERIFIED_TOOLS


def test_verification_tools_are_hidden_once_verified():
    assert ToolName.SUBMIT_VERIFICATION not in VERIFIED_TOOLS
    assert ToolName.GET_ACCOUNT_BALANCE not in PUBLIC_TOOLS


def test_every_account_type_maps_to_a_debit_card():
    assert set(ACCOUNT_TO_DEBIT_CARD) == set(AccountType)


def test_protective_actions():
    assert CardAction.BLOCK_TEMPORARY.is_protective
    assert not CardAction.CHANNEL_ON.is_protective
    assert not CardAction.UNBLOCK.is_protective


def test_tool_call_request_has_no_identity_fields():
    """The LLM's tool call must not be able to carry a customer ID or token."""
    fields = set(ToolCallRequest.model_fields)
    assert fields == {"call_id", "args", "evidence"}
