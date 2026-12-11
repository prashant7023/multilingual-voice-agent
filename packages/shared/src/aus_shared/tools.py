"""Every tool the LLM can request, and which stage exposes it.

The tool *list* shown to the LLM changes once, when the caller is verified. The control
layer still checks every call against the policy table: visibility is not a security control.
"""

from enum import StrEnum


class ToolName(StrEnum):
    # Public stage (L0, L1)
    GET_RATE = "get_rate"
    SEARCH_KNOWLEDGE = "search_knowledge"
    START_VERIFICATION = "start_verification"
    SUBMIT_VERIFICATION = "submit_verification"
    TRANSFER_TO_HUMAN = "transfer_to_human"
    END_CALL = "end_call"

    # Verified stage (L2, L3): data
    GET_ACCOUNT_BALANCE = "get_account_balance"
    GET_FIXED_DEPOSIT = "get_fixed_deposit"
    GET_LOAN_DETAILS = "get_loan_details"
    GET_CREDIT_CARD = "get_credit_card"
    GET_DEBIT_CARD_STATUS = "get_debit_card_status"
    GET_RECENT_TRANSACTIONS = "get_recent_transactions"
    GET_RELATIONSHIP_SUMMARY = "get_relationship_summary"

    # Verified stage: actions
    PREPARE_CARD_ACTION = "prepare_card_action"
    CONFIRM_CARD_ACTION = "confirm_card_action"
    REQUEST_STEP_UP = "request_step_up"


class ToolStage(StrEnum):
    PUBLIC = "public"
    VERIFIED = "verified"


PUBLIC_TOOLS: frozenset[ToolName] = frozenset(
    {
        ToolName.GET_RATE,
        ToolName.SEARCH_KNOWLEDGE,
        ToolName.START_VERIFICATION,
        ToolName.SUBMIT_VERIFICATION,
        ToolName.TRANSFER_TO_HUMAN,
        ToolName.END_CALL,
    }
)

VERIFIED_TOOLS: frozenset[ToolName] = frozenset(ToolName) - {
    ToolName.START_VERIFICATION,
    ToolName.SUBMIT_VERIFICATION,
}


def tools_for_stage(stage: ToolStage) -> frozenset[ToolName]:
    return PUBLIC_TOOLS if stage is ToolStage.PUBLIC else VERIFIED_TOOLS
