"""Our pipeline processors. Order in the pipeline:

transport in -> KeypadRouter -> STT -> InputRedaction -> user aggregator -> LLM
  -> PreSpeechChecks -> TTS -> transport out -> SpeechMonitor -> assistant aggregator

They share one VoiceCall's state, so what actually happened on the line (the caller's words,
whether a read-back finished playing, a keypad press) is recorded by code, never by the LLM.
"""

import asyncio
import re
from typing import TYPE_CHECKING

from loguru import logger
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    EndWorkerFrame,
    Frame,
    InputDTMFFrame,
    InterimTranscriptionFrame,
    InterruptionFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMMessagesAppendFrame,
    LLMTextFrame,
    STTUpdateSettingsFrame,
    TranscriptionFrame,
    TTSSpeakFrame,
    TTSUpdateSettingsFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.turns.user_mute import BaseUserMuteStrategy

from aus_agent.language import ReplyLanguage
from aus_agent.safety.grounding import FALLBACK_EN, FALLBACK_HI
from aus_agent.safety.redaction import redact

if TYPE_CHECKING:
    from aus_agent.voice.call import VoiceCall

_SENTENCE_END = re.compile(r"[.!?।]\s")
KEYPAD_SUBMIT_AFTER_SECONDS = 4.0


class KeypadRouter(FrameProcessor):
    """Keypad digits go to the control layer and nowhere else (no STT, LLM, transcript or log).

    - 1 or 2 right after a read-back: recorded as confirmation evidence, and the LLM is told to
      call confirm_card_action.
    - Anything else: buffered until '#' (or a pause), then sent to the bank's /session/keypad.
    """

    def __init__(self, call: "VoiceCall", **kwargs) -> None:
        super().__init__(**kwargs)
        self.call = call
        self._digits = ""
        self._timer: asyncio.Task | None = None

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if not isinstance(frame, InputDTMFFrame):
            await self.push_frame(frame, direction)
            return
        key = str(frame.button.value)
        state = self.call.state
        if (
            key in ("1", "2")
            and not self._digits
            and state.readback_completed
            and (state.readback_text)
        ):
            state.last_keypad_digit = key
            await self.call.append_system(
                f"The caller pressed {key} on the keypad in reply to the read-back. "
                "Call confirm_card_action.",
                run_llm=True,
            )
            return
        if key == "#":
            await self._submit()
            return
        self._digits += key
        if self._timer:
            self._timer.cancel()
        self._timer = asyncio.create_task(self._submit_later())

    async def _submit_later(self) -> None:
        await asyncio.sleep(KEYPAD_SUBMIT_AFTER_SECONDS)
        await self._submit()

    async def _submit(self) -> None:
        digits, self._digits = self._digits, ""
        if self._timer and self._timer is not asyncio.current_task():
            self._timer.cancel()
        self._timer = None
        if digits:
            await self.call.on_keypad(digits)


class InputRedaction(FrameProcessor):
    """Secrets and long numbers out of the transcript before the LLM and logs; records the
    caller's words and language for the control layer's evidence."""

    def __init__(self, call: "VoiceCall", **kwargs) -> None:
        super().__init__(**kwargs)
        self.call = call

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, InterimTranscriptionFrame):
            frame.text = redact(frame.text).text
        elif isinstance(frame, TranscriptionFrame):
            red = redact(frame.text)
            frame.text = red.text
            note = await self.call.on_caller_words(red)
            if (switch := self.call.take_speech_switch()) is not None:
                # The caller changed language: speech-to-text (just upstream) listens in it
                # from the next utterance; the new voice reaches text-to-speech ahead of the
                # reply, because frames downstream stay in order.
                stt_delta, tts_delta = switch
                await self.push_frame(
                    STTUpdateSettingsFrame(delta=stt_delta), FrameDirection.UPSTREAM
                )
                await self.push_frame(TTSUpdateSettingsFrame(delta=tts_delta), direction)
            if note:
                await self.push_frame(
                    LLMMessagesAppendFrame([{"role": "system", "content": note}], run_llm=False),
                    direction,
                )
        await self.push_frame(frame, direction)


class PreSpeechChecks(FrameProcessor):
    """Every sentence the LLM writes is checked before it reaches text-to-speech.

    Sentences are released as soon as they end, so this adds no delay beyond the sentence
    buffering text-to-speech does anyway. Server-written sentences arrive as TTSSpeakFrame and
    pass untouched.
    """

    def __init__(self, call: "VoiceCall", **kwargs) -> None:
        super().__init__(**kwargs)
        self.call = call
        self._buffer = ""
        self._kept = 0
        self._blocked: list[tuple[str, list[str]]] = []

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMFullResponseStartFrame):
            self._buffer, self._kept, self._blocked = "", 0, []
            await self.push_frame(frame, direction)
        elif isinstance(frame, LLMTextFrame):
            self._buffer += frame.text
            while (m := _SENTENCE_END.search(self._buffer)) is not None:
                sentence, self._buffer = self._buffer[: m.end()], self._buffer[m.end() :]
                await self._release(sentence, direction)
        elif isinstance(frame, LLMFullResponseEndFrame):
            if self._buffer.strip():
                await self._release(self._buffer, direction)
            self._buffer = ""
            if self._blocked:
                await self.call.on_guard_blocked(self._blocked, nothing_kept=self._kept == 0)
            await self.push_frame(frame, direction)
        elif isinstance(frame, InterruptionFrame):
            self._buffer = ""
            await self.push_frame(frame, direction)
        else:
            await self.push_frame(frame, direction)

    async def _release(self, sentence: str, direction: FrameDirection) -> None:
        state = self.call.state
        if state.transfer_phase is not None or state.closing_phase is not None:
            # The line is moving to a person or closing: the server's sentence is the last
            # thing said. Observed 14 Dec: a second reply announced the transfer again.
            self._kept += 1  # not a failure: nothing more should be said
            return
        if self.call.already_spoken(sentence):
            # The LLM repeating a server sentence the caller just heard: drop it quietly.
            # Observed 12 Dec: the outcome of a card block was played twice.
            self._kept += 1  # not a failure: the content was delivered
            return
        problems = self.call.guard.problems(sentence)
        if problems:
            logger.warning(f"Pre-speech check blocked a sentence: {problems}")
            self._blocked.append((sentence, problems))
            return
        self._kept += 1
        self.call.note_agent_text(sentence)
        await self.push_frame(LLMTextFrame(sentence), direction)


class SpeechMonitor(FrameProcessor):
    """Watches what the caller actually heard.

    A read-back counts as completed only when the bot started and then stopped speaking after it
    was queued, without an interruption. After `end_call`, the call ends once the server's
    goodbye has played (or been cut off by the caller). After `transfer_to_human` on the phone,
    the line moves to a person once 'connecting you' has played.
    """

    HANG_UP_DELAY = 0.6  # seconds: lets the phone network play the last audio it holds

    def __init__(self, call: "VoiceCall", **kwargs) -> None:
        super().__init__(**kwargs)
        self.call = call

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        state = self.call.state
        if isinstance(frame, BotStartedSpeakingFrame):
            if state.readback_phase == "queued":
                state.readback_phase = "speaking"
            if state.closing_phase == "queued":
                state.closing_phase = "speaking"
            if state.transfer_phase == "queued":
                state.transfer_phase = "speaking"
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self.call.flush_agent_turn()
            if state.readback_phase == "speaking":
                state.readback_phase = None
                state.readback_completed = True
            if state.closing_phase == "speaking":  # earlier speech does not count
                state.closing_phase = "done"
                self.create_task(self._hang_up(), name="hang-up")
            if state.transfer_phase == "speaking":  # 'connecting you' has played
                state.transfer_phase = "moving"
                self.create_task(self.call.move_line(), name="transfer")
        elif isinstance(frame, InterruptionFrame) and state.readback_phase:
            state.readback_phase = None  # interrupted: the caller did not hear it in full
        await self.push_frame(frame, direction)

    async def _hang_up(self) -> None:
        await asyncio.sleep(self.HANG_UP_DELAY)
        await self.push_frame(EndWorkerFrame(), FrameDirection.UPSTREAM)


class ReadbackMuteStrategy(BaseUserMuteStrategy):
    """The caller is muted while a read-back plays, so a stray 'haan' cannot confirm a sentence
    they have not heard in full, and while the call is being moved to a person."""

    def __init__(self, call: "VoiceCall", **kwargs) -> None:
        super().__init__(**kwargs)
        self.call = call

    async def process_frame(self, frame: Frame) -> bool:
        await super().process_frame(frame)
        state = self.call.state
        return state.readback_phase is not None or state.transfer_phase is not None


def fallback_sentence(lang: ReplyLanguage) -> str:
    """English for English and the preview languages (they get it translated), else Hindi."""
    return FALLBACK_HI if lang in (ReplyLanguage.HINDI, ReplyLanguage.HINGLISH) else FALLBACK_EN


__all__ = [
    "InputRedaction",
    "KeypadRouter",
    "PreSpeechChecks",
    "ReadbackMuteStrategy",
    "SpeechMonitor",
    "TTSSpeakFrame",
    "fallback_sentence",
]
