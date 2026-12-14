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


class WebClaimRequest(BaseModel):
    """The agent claims a demo page ticket before it opens the pipeline (once per ticket)."""

    call_id: str
    token: str


class SessionStartResponse(BaseModel):
    interaction_id: str
    recognised: bool  # the LLM learns only this, never who
    preferred_language: str | None = None


class SessionEndRequest(BaseModel):
    call_id: str
    disposition: Disposition
    # Measured by the agent, for the interaction record. All optional (text mode has none).
    first_response_ms: int | None = None
    latency: dict[str, float] = Field(default_factory=dict)  # p50, p95, max (ms), turns
    languages: list[str] = Field(default_factory=list)


class TurnRequest(BaseModel):
    """One redacted transcript line for the console. Caller lines come after input redaction;
    agent lines are what was sent to text-to-speech. Keypad digits are never turns."""

    call_id: str
    speaker: Literal["caller", "agent"]
    text: str = Field(max_length=2000)
    language: str | None = None
    stage_ms: dict[str, float] = Field(default_factory=dict)  # e.g. user_to_bot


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


class TransferLineRequest(BaseModel):
    """Sent by the agent's telephony code once the 'connecting you' sentence has played."""

    call_id: str
    language: str | None = None  # the caller's language, for any sentence the bank writes


class TransferLineResponse(BaseModel):
    """`moved`: the provider accepted the transfer. Otherwise `say` is spoken and the call
    ends. Never carries the desk's number."""

    moved: bool
    say: str | None = None


class TransferTarget(BaseModel):
    """Who to ring. Goes from the bank to the telephony webhook only, never to the LLM."""

    desk_number: str
    caller_id: str


class DialResultRequest(BaseModel):
    """What the provider reported when the desk's phone stopped ringing or the call ended."""

    call_id: str
    handoff_id: str
    dial_status: str


class KeypadResponse(BaseModel):
    """What pipeline code needs after keypad input: what to say, and whether the caller's
    level changed (so it can switch the LLM's tool list). Never the digits themselves."""

    accepted: bool
    status: str | None = None
    say: str | None = None
    auth_level: int | None = None
