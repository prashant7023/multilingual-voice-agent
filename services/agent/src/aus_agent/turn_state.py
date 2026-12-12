"""Per-call state shared by pipeline processors, the text agent and tool handlers.

Code writes what actually happened on the line (the caller's words, whether the read-back was
delivered in full, a keypad press). Tool calls read it to build TurnEvidence for the bank.
The LLM can neither read nor write this object.
"""

from dataclasses import dataclass

from aus_shared.api import TurnEvidence
from aus_shared.tools import ToolStage


@dataclass
class TurnState:
    call_id: str
    stage: ToolStage = ToolStage.PUBLIC
    auth_level: int = 0
    last_user_transcript: str | None = None
    detected_language: str | None = None
    readback_text: str | None = None  # the server's read-back for the pending action
    readback_completed: bool = False  # set only when that exact text was delivered
    readback_phase: str | None = None  # voice: "queued" -> "speaking" -> None when heard in full
    pending_id: str | None = None  # from prepare; attached to confirm by code, not the LLM
    last_keypad_digit: str | None = None
    transfer_requested: bool = False
    ended: bool = False
    closing_phase: str | None = None  # voice: "queued" -> "speaking" while the goodbye plays
    transfer_phase: str | None = None  # phone: "queued" -> "speaking" -> "moving" to a person

    def evidence(self) -> TurnEvidence:
        return TurnEvidence(
            last_user_transcript=self.last_user_transcript,
            readback_completed=self.readback_completed,
            keypad_digit=self.last_keypad_digit,
            detected_language=self.detected_language,
        )
