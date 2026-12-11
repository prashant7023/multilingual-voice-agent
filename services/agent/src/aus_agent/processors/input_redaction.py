"""Removes spoken secrets before the LLM and the logs see the transcript. Phase 4.

- OTP / PIN / CVV phrases with digits, and runs of 9+ digits (card or account numbers),
  are replaced with a marker and a `secret.redacted` audit event is sent.
- Records the caller's raw words and detected language in TurnState for confirmation
  evidence. The raw words are held in memory for this turn only, never persisted.
"""

from pipecat.frames.frames import Frame, TranscriptionFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from aus_agent.turn_state import TurnState


class InputRedaction(FrameProcessor):
    def __init__(self, state: TurnState, **kwargs) -> None:
        super().__init__(**kwargs)
        self.state = state

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, TranscriptionFrame):
            self.state.last_user_transcript = frame.text
            self.state.detected_language = str(frame.language) if frame.language else None
            # Phase 4: redact secrets in frame.text before pushing
        await self.push_frame(frame, direction)
