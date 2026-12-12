"""Request bodies between the agent service and the bank service."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from aus_shared.events import CallChannel, Disposition


class TurnEvidence(BaseModel):
    """Facts about the caller's turn, attached by pipeline code, never by the LLM.

    `confirm_card_action` is decided from this evidence. The LLM cannot assert consent.
    """

    last_user_transcript: str | None = None
    readback_completed: bool = False
    keypad_digit: str | None = Field(default=None, pattern=r"^[0-9*#]$")
    detected_language: str | None = None


class ToolCallRequest(BaseModel):
    call_id: str
    args: dict[str, Any] = Field(default_factory=dict)
    evidence: TurnEvidence = Field(default_factory=TurnEvidence)


class SessionStartRequest(BaseModel):
    call_id: str
    caller_number: str | None = None  # from the telephony Answer URL, never from the LLM
    channel: CallChannel = CallChannel.PHONE


class SessionStartResponse(BaseModel):
    interaction_id: str
    recognised: bool  # the LLM learns only this, never who
    preferred_language: str | None = None


class SessionEndRequest(BaseModel):
    call_id: str
    disposition: Disposition


class KeypadRequest(BaseModel):
    """Digits typed on the phone keypad. They go straight to the control layer."""

    call_id: str
    digits: str = Field(pattern=r"^[0-9*#]{1,16}$")


AgentEventType = Literal["guard.blocked", "secret.redacted", "language.set"]


class AgentEventRequest(BaseModel):
    """Safety events the agent records in the call's audit trail. Never carries raw text
    that was blocked or redacted, only what kind of problem it was."""

    call_id: str
    type: AgentEventType
    summary: dict[str, Any] = Field(default_factory=dict)


class KeypadResponse(BaseModel):
    """What pipeline code needs after keypad input: what to say, and whether the caller's
    level changed (so it can switch the LLM's tool list). Never the digits themselves."""

    accepted: bool
    status: str | None = None
    say: str | None = None
    auth_level: int | None = None
