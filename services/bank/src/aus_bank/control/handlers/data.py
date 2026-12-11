"""Personal data tools. Own data only, narrow fields, masked identifiers. Phase 3.

Each returns `needs_clarification` with options when the caller has several matching
products and gave no usable hint. Derived figures come from aus_bank.core.derived.
"""

from typing import Any

from aus_bank.control.context import ToolContext
from aus_bank.control.registry import tool
from aus_shared.envelope import ToolResult
from aus_shared.tools import ToolName


@tool(ToolName.GET_ACCOUNT_BALANCE)
async def get_account_balance(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: account_hint (optional) - what the caller said, e.g. 'Royale wala' or '4821'."""
    raise NotImplementedError("Phase 3")


@tool(ToolName.GET_FIXED_DEPOSIT)
async def get_fixed_deposit(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Principal, rate, maturity date, days left, estimated maturity amount."""
    raise NotImplementedError("Phase 3")


@tool(ToolName.GET_LOAN_DETAILS)
async def get_loan_details(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Outstanding, EMI, EMIs paid and left, next due date."""
    raise NotImplementedError("Phase 3")


@tool(ToolName.GET_CREDIT_CARD)
async def get_credit_card(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Type, last 4, outstanding, limit, available limit, due and bill dates."""
    raise NotImplementedError("Phase 3")


@tool(ToolName.GET_DEBIT_CARD_STATUS)
async def get_debit_card_status(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: card_hint (optional). Type, last 4, block status, the three channel switches."""
    raise NotImplementedError("Phase 3")


@tool(ToolName.GET_RECENT_TRANSACTIONS)
async def get_recent_transactions(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: account_hint (optional), count (max 5)."""
    raise NotImplementedError("Phase 3")


@tool(ToolName.GET_RELATIONSHIP_SUMMARY)
async def get_relationship_summary(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Products held, one headline figure each."""
    raise NotImplementedError("Phase 3")
