"""Text shaping for the voice. Phase 4.

- "ending 4821" -> spaced digits so they are read one by one
- amounts in Indian grouping (lakh, crore) where the voice needs help
- dates in words
"""

from pipecat.frames.frames import Frame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor


class Normaliser(FrameProcessor):
    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        await self.push_frame(frame, direction)
