"""The single result shape every tool returns. See docs/design/control-layer.md, "Tool results"."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class ResultStatus(StrEnum):
    OK = "ok"
    NEEDS_CLARIFICATION = "needs_clarification"  # ambiguous request: ask, don't guess
    NEEDS_VERIFICATION = "needs_verification"  # below the tool's required level
    NEEDS_STEP_UP = "needs_step_up"  # risk-increasing action needs L3
    NOT_CONFIRMED = "not_confirmed"  # caller's reply was not a clear yes
    DENIED = "denied"  # policy refuses it (other customer, locked, forbidden)
    NOT_FOUND = "not_found"  # nothing matches for this customer
    UNAVAILABLE = "unavailable"  # bank call failed or timed out; claim nothing


class ReasonCode(StrEnum):
    AUTH_REQUIRED = "AUTH_REQUIRED"
    STEP_UP_REQUIRED = "STEP_UP_REQUIRED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"  # deliberately generic: never says which field
    VERIFICATION_LOCKED = "VERIFICATION_LOCKED"
    NOT_REGISTERED = "NOT_REGISTERED"
    OTHER_CUSTOMER = "OTHER_CUSTOMER"
    AMBIGUOUS = "AMBIGUOUS"
    ALREADY_DONE = "ALREADY_DONE"
    CARD_PERMANENTLY_BLOCKED = "CARD_PERMANENTLY_BLOCKED"
    CARD_BLOCKED = "CARD_BLOCKED"  # e.g. switching a channel on while the card is blocked
    NOT_SUPPORTED = "NOT_SUPPORTED"  # e.g. channel controls on a credit card
    INVALID_REQUEST = "INVALID_REQUEST"
    PENDING_EXPIRED = "PENDING_EXPIRED"
    PENDING_UNKNOWN = "PENDING_UNKNOWN"
    READBACK_INCOMPLETE = "READBACK_INCOMPLETE"
    UNCLEAR_REPLY = "UNCLEAR_REPLY"
    CALLER_DECLINED = "CALLER_DECLINED"
    SECRET_REFUSED = "SECRET_REFUSED"  # OTP/PIN/CVV offered by voice
    NO_APPROVED_CONTENT = "NO_APPROVED_CONTENT"
    BANK_ERROR = "BANK_ERROR"
    BANK_TIMEOUT = "BANK_TIMEOUT"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"


class ToolResult(BaseModel):
    """What the control layer returns to the agent for every tool call."""

    status: ResultStatus
    data: dict[str, Any] = Field(
        default_factory=dict,
        description="Only the fields this request needs; identifiers masked.",
    )
    options: list[str] = Field(
        default_factory=list,
        description="Choices to offer when status is needs_clarification.",
    )
    say: str | None = Field(
        default=None,
        description="Server-written sentence. Read-backs and outcomes must be spoken as given.",
    )
    facts: list[str] = Field(
        default_factory=list,
        description="Numbers and dates the agent may speak this turn (pre-speech grounding check).",
    )
    reason: ReasonCode | None = None
    reference: str | None = Field(default=None, description="Reference number for actions.")
    simulated: bool = True

    @classmethod
    def ok(cls, data: dict[str, Any], facts: list[str] | None = None, **kw: Any) -> "ToolResult":
        return cls(status=ResultStatus.OK, data=data, facts=facts or [], **kw)

    @classmethod
    def refused(cls, status: ResultStatus, reason: ReasonCode, **kw: Any) -> "ToolResult":
        return cls(status=status, reason=reason, **kw)
