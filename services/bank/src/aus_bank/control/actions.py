"""Two-step card actions: prepare (server-written read-back) then confirm. Phase 3.

- a pending action is tied to one call, one card and one action, expires, and works once
- confirm executes only on a clear yes after a completed read-back
- the outcome sentence is written from the bank's reply; a failure is reported as a failure
- every status change posts a simulated SMS
"""

from typing import Any

from aus_bank.control.context import ToolContext
from aus_shared.envelope import ToolResult


async def prepare(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    raise NotImplementedError("Phase 3")


async def confirm(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    raise NotImplementedError("Phase 3")
