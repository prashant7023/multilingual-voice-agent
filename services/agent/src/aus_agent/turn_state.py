"""Per-call state shared by pipeline processors and tool handlers.

Processors write what actually happened on the line (the caller's raw words, whether the
read-back finished playing). Tool handlers read it to build TurnEvidence for the bank.
The LLM can neither read nor write this object.
"""

from dataclasses import dataclass, field

from aus_shared.api import TurnEvidence
from aus_shared.tools import ToolStage


@dataclass
class TurnState:
    call_id: str
    stage: ToolStage = ToolStage.PUBLIC
    last_user_transcript: str | None = None
    detected_language: str | None = None
    readback_in_progress: bool = False
    readback_completed: bool = False
    last_keypad_digit: str | None = None
    expecting_keypad: bool = False  # set while verification or a one-time code is expected
    facts_this_call: set[str] = field(default_factory=set)  # grounding for pre-speech checks
    successful_actions: list[str] = field(default_factory=list)

    def evidence(self) -> TurnEvidence:
        return TurnEvidence(
            last_user_transcript=self.last_user_transcript,
            readback_completed=self.readback_completed,
            keypad_digit=self.last_keypad_digit,
            detected_language=self.detected_language,
        )
