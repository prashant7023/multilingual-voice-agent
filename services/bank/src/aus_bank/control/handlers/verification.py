"""Verification tools. Logic lives in aus_bank.control.verification."""

from typing import Any

from aus_bank.control.context import ToolContext
from aus_bank.control.registry import tool
from aus_shared.envelope import ToolResult
from aus_shared.tools import ToolName


@tool(ToolName.START_VERIFICATION)
async def start_verification(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Puts the keypad router into 'expecting verification digits' and returns the
    instruction to speak. Refuses with NOT_REGISTERED if the caller was not recognised."""
    raise NotImplementedError("Phase 3")


@tool(ToolName.SUBMIT_VERIFICATION)
async def submit_verification(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Spoken fallback. args: factor, value. Keypad entries arrive via /session/keypad instead."""
    raise NotImplementedError("Phase 3")
