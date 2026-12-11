"""Fault injection for the mock bank: make chosen calls slow, fail or time out.

Set from the console's demo controls and from the eval harness. Used to prove that a failed
bank call is reported as a failure, never as a success.
"""

import asyncio
from dataclasses import dataclass
from enum import StrEnum

from aus_shared.tools import ToolName


class FaultMode(StrEnum):
    NONE = "none"
    SLOW = "slow"  # adds delay but succeeds
    ERROR = "error"  # raises
    TIMEOUT = "timeout"  # sleeps past the tool timeout


class InjectedFault(Exception):
    pass


@dataclass
class FaultPlan:
    mode: FaultMode = FaultMode.NONE
    tool: ToolName | None = None  # None = any tool
    remaining: int = 0  # how many calls to affect
    delay_seconds: float = 1.0


_plan = FaultPlan()


def set_fault(plan: FaultPlan) -> None:
    global _plan
    _plan = plan


def clear_fault() -> None:
    set_fault(FaultPlan())


def current_fault() -> FaultPlan:
    return _plan


async def before_bank_call(tool: ToolName) -> None:
    plan = _plan
    if plan.mode is FaultMode.NONE or plan.remaining <= 0:
        return
    if plan.tool is not None and plan.tool != tool:
        return
    plan.remaining -= 1
    if plan.mode is FaultMode.SLOW:
        await asyncio.sleep(plan.delay_seconds)
    elif plan.mode is FaultMode.ERROR:
        raise InjectedFault(f"injected error on {tool}")
    elif plan.mode is FaultMode.TIMEOUT:
        await asyncio.sleep(3600)
