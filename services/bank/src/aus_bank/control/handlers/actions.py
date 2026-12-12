"""Card action tools. Logic lives in aus_bank.control.actions."""

from typing import Any

from aus_bank.control import actions, verification
from aus_bank.control.context import ToolContext
from aus_bank.control.registry import tool
from aus_shared.envelope import ToolResult
from aus_shared.tools import ToolName


@tool(ToolName.PREPARE_CARD_ACTION)
async def prepare_card_action(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: card_hint, action (CardAction), channel (CardChannel, for channel actions)."""
    return await actions.prepare(ctx, args)


@tool(ToolName.CONFIRM_CARD_ACTION)
async def confirm_card_action(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: pending_id only. Consent is read from ctx.evidence, never from args."""
    return await actions.confirm(ctx, args)


@tool(ToolName.REQUEST_STEP_UP)
async def request_step_up(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Send a simulated one-time code; the caller types it on the keypad."""
    return await verification.issue_otp(ctx)
