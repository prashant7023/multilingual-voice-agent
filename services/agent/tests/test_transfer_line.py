"""Moving a phone call to the desk, and silence once a transfer or goodbye is under way.

Found by voice, 14 Dec 2026 (AU-20261214-001124): the agent waited for Plivo to close the
stream, but Plivo holds the transfer until the stream has closed, so the caller sat in 30 s of
silence; and a second LLM reply announced the transfer again.
"""

import asyncio
from types import SimpleNamespace

from pipecat.frames.frames import EndFrame, LLMTextFrame
from pipecat.processors.frame_processor import FrameDirection

from aus_agent.turn_state import TurnState
from aus_agent.voice.call import VoiceCall
from aus_agent.voice.processors import PreSpeechChecks
from aus_shared.api import TransferLineResponse


class _Worker:
    def __init__(self) -> None:
        self.frames: list = []
        self.tasks: list[str | None] = []

    async def queue_frame(self, frame) -> None:
        self.frames.append(frame)

    def create_task(self, coro, name=None):
        self.tasks.append(name)
        coro.close()


class _Bank:
    async def transfer_line(self, call_id: str, language: str | None) -> TransferLineResponse:
        return TransferLineResponse(moved=True, say=None)


def test_a_moved_call_closes_its_stream_at_once():
    call = SimpleNamespace(
        call_id="c1", state=TurnState(call_id="c1"), worker=_Worker(), bank=_Bank()
    )
    asyncio.run(VoiceCall.move_line(call))
    assert call.state.ended
    assert [type(f) for f in call.worker.frames] == [EndFrame]
    assert call.worker.tasks == []  # no 30 s wait for Plivo to close it


def _checks(**phases) -> tuple[PreSpeechChecks, list]:
    state = TurnState(call_id="c1")
    for name, value in phases.items():
        setattr(state, name, value)
    noted: list[str] = []
    call = SimpleNamespace(
        state=state,
        already_spoken=lambda s: False,
        guard=SimpleNamespace(problems=lambda s: []),
        note_agent_text=noted.append,
    )
    checks = PreSpeechChecks(call)
    pushed: list = []

    async def push(frame, direction=FrameDirection.DOWNSTREAM):
        pushed.append(frame)

    checks.push_frame = push
    return checks, pushed


def test_llm_text_is_not_spoken_while_the_line_moves_or_closes():
    for phases in ({"transfer_phase": "queued"}, {"closing_phase": "speaking"}):
        checks, pushed = _checks(**phases)
        asyncio.run(checks._release("मैं आपको team से जोड़ रही हूँ।", FrameDirection.DOWNSTREAM))
        assert pushed == [], phases


def test_llm_text_is_spoken_in_an_ordinary_turn():
    checks, pushed = _checks()
    asyncio.run(checks._release("जी, मैं सुन रही हूँ।", FrameDirection.DOWNSTREAM))
    assert [type(f) for f in pushed] == [LLMTextFrame]
