"""Checks on every sentence between the LLM and text-to-speech. Phase 4.

1. Numbers are grounded: every amount, rate and date appears in this call's tool facts.
2. No unearned success claim: "blocked", "done", "ho gaya" only after a matching
   successful action in this call.
3. No run of 9+ digits, apart from listed helpline numbers.
4. No OTP, PIN or CVV being repeated back.

A failing sentence is dropped (or replaced by the server's outcome sentence) and a
`guard.blocked` audit event is sent. See docs/design/control-layer.md.
"""

from pipecat.frames.frames import Frame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from aus_agent.turn_state import TurnState


class PreSpeechChecks(FrameProcessor):
    def __init__(self, state: TurnState, **kwargs) -> None:
        super().__init__(**kwargs)
        self.state = state

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        # Phase 4: aggregate LLM text into sentences, check each, then push
        await self.push_frame(frame, direction)
