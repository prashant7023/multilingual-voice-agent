"""Verification: knowledge factors, generic failure, lockout, one-time codes. Phase 3.

Rules (docs/design/control-layer.md):
- one generic result, never which field was wrong
- three failures lock verification for the call and the customer for 30 minutes
- answers are compared as keyed hashes and never stored
- one-time codes are keypad-only and stored only as hashes
"""

from aus_bank.control.context import ToolContext
from aus_shared.auth import CaptureMethod, VerificationFactor


async def check_factor(
    ctx: ToolContext, factor: VerificationFactor, value: str, method: CaptureMethod
) -> bool:
    raise NotImplementedError("Phase 3")


async def issue_otp(ctx: ToolContext) -> None:
    """Create a challenge and post the code to the simulated SMS inbox."""
    raise NotImplementedError("Phase 3")


async def check_otp(ctx: ToolContext, digits: str) -> bool:
    raise NotImplementedError("Phase 3")
