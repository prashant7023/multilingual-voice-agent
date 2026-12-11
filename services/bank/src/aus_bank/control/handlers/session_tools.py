"""Transfer and end-of-call tools."""

from typing import Any

from aus_bank.control.context import ToolContext
from aus_bank.control.registry import tool
from aus_shared.envelope import ToolResult
from aus_shared.tools import ToolName


@tool(ToolName.TRANSFER_TO_HUMAN)
async def transfer_to_human(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: department, reason_code, summary. Stores the context packet, then asks
    aus_bank.telephony to move the call. Phase 3."""
    raise NotImplementedError("Phase 3")


@tool(ToolName.END_CALL)
async def end_call(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: disposition. The agent hangs up after speaking the closing line. Phase 3."""
    raise NotImplementedError("Phase 3")
