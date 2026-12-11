import pytest

from aus_bank.control.policy import load_policy
from aus_shared.auth import AuthLevel
from aus_shared.envelope import ReasonCode
from aus_shared.events import Decision
from aus_shared.tools import PUBLIC_TOOLS, ToolName

policy = load_policy()


def test_every_tool_has_a_policy_rule():
    assert set(policy.tools) == set(ToolName)


def test_public_tools_need_no_verification():
    for name in PUBLIC_TOOLS:
        assert policy.tools[name].min_level == AuthLevel.L0_ANONYMOUS, name


def test_personal_data_needs_verification():
    for name in (ToolName.GET_ACCOUNT_BALANCE, ToolName.GET_RECENT_TRANSACTIONS):
        assert (
            policy.decide(name, {}, AuthLevel.L1_RECOGNISED).decision is Decision.NEEDS_VERIFICATION
        )
        assert policy.decide(name, {}, AuthLevel.L2_VERIFIED).allowed


@pytest.mark.parametrize(
    ("action", "level_needed"),
    [
        ("block_temporary", AuthLevel.L2_VERIFIED),
        ("block_permanent", AuthLevel.L2_VERIFIED),
        ("channel_off", AuthLevel.L2_VERIFIED),
        ("unblock", AuthLevel.L3_STEP_UP),
        ("channel_on", AuthLevel.L3_STEP_UP),
    ],
)
def test_action_levels(action, level_needed):
    assert policy.required_level(ToolName.PREPARE_CARD_ACTION, {"action": action}) == level_needed


def test_risk_increasing_action_at_l2_asks_for_step_up():
    d = policy.decide(ToolName.PREPARE_CARD_ACTION, {"action": "channel_on"}, AuthLevel.L2_VERIFIED)
    assert d.decision is Decision.NEEDS_STEP_UP
    assert d.reason is ReasonCode.STEP_UP_REQUIRED


def test_action_before_verification_asks_for_verification_not_step_up():
    d = policy.decide(
        ToolName.PREPARE_CARD_ACTION, {"action": "channel_on"}, AuthLevel.L0_ANONYMOUS
    )
    assert d.decision is Decision.NEEDS_VERIFICATION


def test_limits_match_design():
    assert policy.limits.verification_attempts == 3
    assert policy.limits.pending_action_ttl_seconds == 90
    assert policy.limits.max_transactions == 5
