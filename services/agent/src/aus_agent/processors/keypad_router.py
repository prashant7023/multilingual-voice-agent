"""Keypad digits go to the control layer and nowhere else.

Control-layer rule: keypad digits never reach speech models, the LLM, transcripts or logs.
This processor swallows every DTMF frame so nothing downstream can see it.
Phase 5: buffer digits until '#', send them to the bank's /session/keypad, and speak its reply;
a single 1 or 2 during a read-back becomes confirmation evidence.
"""

from pipecat.frames.frames import Frame, InputDTMFFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from aus_agent.turn_state import TurnState


class KeypadRouter(FrameProcessor):
    def __init__(self, state: TurnState, **kwargs) -> None:
        super().__init__(**kwargs)
        self.state = state

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, InputDTMFFrame):
            return  # Phase 5: route to the control layer
        await self.push_frame(frame, direction)
