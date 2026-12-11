"""Knowledge tools. Logic lives in aus_bank.knowledge."""

from typing import Any

from aus_bank.control.context import ToolContext
from aus_bank.control.registry import tool
from aus_shared.envelope import ToolResult
from aus_shared.tools import ToolName


@tool(ToolName.GET_RATE)
async def get_rate(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: product, variant?, tenure_days?, amount?. Exact rows from the rates table,
    or needs_clarification when the question matches several rows."""
    raise NotImplementedError("Phase 3")


@tool(ToolName.SEARCH_KNOWLEDGE)
async def search_knowledge(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: query (English, written by the LLM). Approved passages with their IDs."""
    raise NotImplementedError("Phase 3")
