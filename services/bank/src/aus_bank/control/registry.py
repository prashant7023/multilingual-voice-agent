"""Tool name -> handler. Handlers register themselves with @tool on import."""

from collections.abc import Awaitable, Callable
from typing import Any

from aus_bank.control.context import ToolContext
from aus_shared.envelope import ToolResult
from aus_shared.tools import ToolName

ToolHandler = Callable[[ToolContext, dict[str, Any]], Awaitable[ToolResult]]

_HANDLERS: dict[ToolName, ToolHandler] = {}


def tool(name: ToolName) -> Callable[[ToolHandler], ToolHandler]:
    def register(fn: ToolHandler) -> ToolHandler:
        if name in _HANDLERS:
            raise RuntimeError(f"Handler for {name} registered twice")
        _HANDLERS[name] = fn
        return fn

    return register


def get_handler(name: ToolName) -> ToolHandler:
    return _HANDLERS[name]


def registered_tools() -> frozenset[ToolName]:
    return frozenset(_HANDLERS)


def load_handlers() -> None:
    """Import every handler module so each registers its tools."""
    from aus_bank.control.handlers import (  # noqa: F401
        actions,
        data,
        knowledge,
        session_tools,
        verification,
    )
