"""Verification tools. Logic lives in aus_bank.control.verification."""

from typing import Any

from aus_bank.control import verification
from aus_bank.control.context import ToolContext
from aus_bank.control.registry import tool
from aus_shared.auth import CaptureMethod, VerificationFactor
from aus_shared.envelope import ReasonCode, ResultStatus, ToolResult
from aus_shared.tools import ToolName

SPOKEN_FACTORS = {VerificationFactor.DATE_OF_BIRTH, VerificationFactor.DEBIT_CARD_LAST4,
                  VerificationFactor.CREDIT_CARD_LAST4}  # fmt: skip


@tool(ToolName.START_VERIFICATION)
async def start_verification(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Puts the call into 'expecting verification digits' and returns the instruction to speak.
    Refuses with NOT_REGISTERED if the caller was not recognised."""
    return await verification.start(ctx)


@tool(ToolName.SUBMIT_VERIFICATION)
async def submit_verification(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Spoken fallback. args: factor, value. Keypad entries arrive via /session/keypad instead.
    One-time codes are refused here: they are keypad-only."""
    try:
        factor = VerificationFactor(args.get("factor", ""))
    except ValueError:
        return ToolResult.refused(ResultStatus.DENIED, ReasonCode.INVALID_REQUEST)
    if factor not in SPOKEN_FACTORS:
        return ToolResult.refused(ResultStatus.DENIED, ReasonCode.SECRET_REFUSED)
    return await verification.check_factor(
        ctx, factor, str(args.get("value", "")), CaptureMethod.SPOKEN
    )
