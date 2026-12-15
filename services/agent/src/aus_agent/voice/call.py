"""One voice call: session, tool handlers, the Pipecat pipeline and its lifecycle.

Shares the text agent's prompt, tool schemas, safety checks and language tracker. Differences
that come from audio:
- Server-written sentences (`say`) are spoken by code straight to text-to-speech, verbatim;
  the LLM is told they were already spoken.
- A read-back counts as completed only when it finished playing (SpeechMonitor), and the caller
  is muted while it plays.
- Keypad digits go to the bank from the KeypadRouter, never to the LLM.
"""

import asyncio
import time
from typing import Any

from loguru import logger
from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    EndFrame,
    FunctionCallResultProperties,
    LLMMessagesAppendFrame,
    LLMSetToolsFrame,
    TTSSpeakFrame,
)
from pipecat.observers.user_bot_latency_observer import UserBotLatencyObserver
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker, ProcessorUnusablePolicy
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.services.llm_service import FunctionCallParams
from pipecat.services.settings import ServiceSettings
from pipecat.transports.base_transport import BaseTransport
from pipecat.turns.user_mute import FunctionCallUserMuteStrategy
from pipecat.turns.user_start import MinWordsUserTurnStartStrategy, VADUserTurnStartStrategy
from pipecat.turns.user_stop import ExternalUserTurnStopStrategy, SpeechTimeoutUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import (
    StrategyMode,
    UserTurnStrategies,
    UserTurnStrategiesParams,
)

from aus_agent.bank_client import BankClient
from aus_agent.brain.agent import GREETING, REPAIR_NOTE, VERIFIED_NOTE
from aus_agent.brain.agent import is_readback as _is_readback
from aus_agent.brain.prompt import call_note, kb_numbers
from aus_agent.config import AgentSettings
from aus_agent.language import (
    LanguageTracker,
    ReplyLanguage,
    from_preference,
    is_preview,
    speech_code,
)
from aus_agent.safety.grounding import FALLBACK_EN, Grounding, normalise
from aus_agent.safety.redaction import Redaction
from aus_agent.services import (
    PHONE_SAMPLE_RATE,
    make_llm,
    make_stt,
    make_tts,
    stt_switch,
    tts_switch,
    voice_for,
)
from aus_agent.tools import SPECS, specs_for_stage
from aus_agent.translate import translator_for
from aus_agent.turn_state import TurnState
from aus_agent.voice.processors import (
    InputRedaction,
    KeypadRouter,
    PreSpeechChecks,
    ReadbackMuteStrategy,
    SpeechMonitor,
    fallback_sentence,
)
from aus_shared.envelope import ResultStatus
from aus_shared.events import CallChannel, Disposition
from aus_shared.tools import ToolName, ToolStage

VOICE_NOTE = (
    "This is a live phone call. When a tool result contains `already_spoken`, that exact text "
    "has already been played to the caller: never repeat or rephrase it. After such a result, "
    "say nothing more unless one short follow-up is truly needed."
)
# Short acknowledgements while a lookup runs. They never imply success or failure.
FILLERS = {
    ReplyLanguage.ENGLISH: "One moment.",
    ReplyLanguage.HINDI: "जी, एक second।",
    ReplyLanguage.HINGLISH: "जी, एक second।",
}
FILLER_TOOLS = {
    ToolName.GET_ACCOUNT_BALANCE,
    ToolName.GET_FIXED_DEPOSIT,
    ToolName.GET_LOAN_DETAILS,
    ToolName.GET_CREDIT_CARD,
    ToolName.GET_DEBIT_CARD_STATUS,
    ToolName.GET_RECENT_TRANSACTIONS,
    ToolName.GET_RELATIONSHIP_SUMMARY,
    ToolName.GET_RATE,
    ToolName.SEARCH_KNOWLEDGE,
}
STATE_CHANGING = {ToolName.CONFIRM_CARD_ACTION, ToolName.TRANSFER_TO_HUMAN}
# Channels with a Plivo line to move on transfer (eval_audio = the Plivo simulator).
PHONE_LINE = {CallChannel.PHONE, CallChannel.EVAL_AUDIO}
# Lines a transfer is handed over on once 'connecting you' has played. On the demo page the
# bank answers with a sentence instead (no desk phone to move a browser call to).
HANDOVER_LINES = PHONE_LINE | {CallChannel.BROWSER}


def schemas(stage: ToolStage) -> ToolsSchema:
    return ToolsSchema(
        standard_tools=[
            FunctionSchema(
                name=s.name.value,
                description=s.description,
                properties=s.properties,
                required=list(s.required),
            )
            for s in specs_for_stage(stage)
        ]
    )


class VoiceCall:
    def __init__(
        self,
        bank: BankClient,
        settings: AgentSettings,
        call_id: str,
        caller_number: str | None,
        channel: CallChannel,
        sample_rate: int = PHONE_SAMPLE_RATE,
    ) -> None:
        self.bank, self.settings = bank, settings
        self.call_id, self.caller_number, self.channel = call_id, caller_number, channel
        self.sample_rate = sample_rate
        self.state = TurnState(call_id=call_id)
        self.lang = LanguageTracker()
        self.guard = Grounding(kb_numbers=set(kb_numbers()))
        self.translator = translator_for(settings)
        # Speech settings to send after a language switch (taken by InputRedaction).
        self._speech_switch: tuple[ServiceSettings, ServiceSettings] | None = None
        self._warm_task: asyncio.Task | None = None
        self.worker: PipelineWorker | None = None
        self.recognised = False
        self.interaction_id: str | None = None
        self.latencies_ms: list[float] = []
        self._first_words = True
        self._spoken_this_turn: list[str] = []  # server sentences played since the caller spoke
        # Transcript lines for the console, sent in order by one background task.
        self._turn_queue: asyncio.Queue | None = None
        self._turn_sender: asyncio.Task | None = None
        self._agent_lines: list[str] = []
        self._turn_latency_ms: float | None = None
        self.first_response_ms: float | None = None

    # --- lifecycle -----------------------------------------------------------------
    async def start_session(self) -> None:
        session = await self.bank.start_session(self.call_id, self.caller_number, self.channel)
        self.recognised, self.interaction_id = session.recognised, session.interaction_id
        if (preferred := from_preference(session.preferred_language)) is not None:
            # The customer's record names a preview language: start the call in it.
            self.lang = LanguageTracker(preferred)
            self._use_language()
            await self.translator.warm(
                [GREETING[ReplyLanguage.ENGLISH], FILLERS[ReplyLanguage.ENGLISH], FALLBACK_EN],
                preferred,
            )
        logger.info(
            f"Call {self.call_id}: interaction {self.interaction_id}, recognised={self.recognised}"
            f", language {self.lang.current.value}"
        )

    async def end_session(self) -> None:
        disposition = (
            Disposition.TRANSFERRED if self.state.transfer_requested else Disposition.ANSWERED
        )
        await self._close_transcript()
        latency: dict[str, float] = {}
        if self.latencies_ms:
            ordered = sorted(self.latencies_ms)
            latency = {
                "p50_ms": round(ordered[len(ordered) // 2]),
                "p95_ms": round(ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]),
                "max_ms": round(ordered[-1]),
                "turns": len(ordered),
            }
            logger.info(
                f"Call {self.call_id} latency: p50 {latency['p50_ms']:.0f} ms, "
                f"max {latency['max_ms']:.0f} ms over {len(ordered)} turns"
            )
        try:
            await self.bank.end_session(
                self.call_id,
                disposition,
                first_response_ms=round(self.first_response_ms) if self.first_response_ms else None,
                latency=latency,
                languages=sorted(self.lang.seen or {self.lang.current.value}),
            )
        except Exception as exc:  # the call is over either way; never raise on hang-up
            logger.warning(f"end_session failed: {exc}")
        await self.translator.close()

    # --- transcript for the console --------------------------------------------------
    def _post_turn(self, speaker: str, text: str, stage_ms: dict[str, float] | None = None) -> None:
        if not text.strip():
            return
        if self._turn_queue is None:
            self._turn_queue = asyncio.Queue()
            self._turn_sender = asyncio.create_task(self._send_turns(self._turn_queue))
        language = self.state.detected_language or self.lang.current.value
        self._turn_queue.put_nowait((speaker, text, language, stage_ms))

    async def _send_turns(self, queue: asyncio.Queue) -> None:
        while (item := await queue.get()) is not None:
            speaker, text, language, stage_ms = item
            await self.bank.turn(self.call_id, speaker, text, language, stage_ms)

    def note_agent_text(self, text: str) -> None:
        """A sentence sent to text-to-speech (LLM sentences after the checks, server
        sentences, fillers). Posted as one agent line when the bot stops speaking."""
        self._agent_lines.append(text.strip())

    def flush_agent_turn(self) -> None:
        if not self._agent_lines:
            return
        stage = {"user_to_bot": round(self._turn_latency_ms)} if self._turn_latency_ms else None
        self._post_turn("agent", " ".join(self._agent_lines), stage)
        self._agent_lines, self._turn_latency_ms = [], None

    async def _close_transcript(self) -> None:
        self.flush_agent_turn()
        if self._turn_queue is None or self._turn_sender is None:
            return
        self._turn_queue.put_nowait(None)
        try:
            await asyncio.wait_for(self._turn_sender, timeout=5.0)
        except TimeoutError:
            logger.warning(f"Call {self.call_id}: transcript lines still unsent at hang-up")

    async def greet(self) -> None:
        greeting = GREETING[ReplyLanguage.HINGLISH]
        if is_preview(self.lang.current):
            greeting = await self.localise(GREETING[ReplyLanguage.ENGLISH])
        self.guard.add_server_sentence(greeting)
        self.note_agent_text(greeting)
        await self.worker.queue_frame(TTSSpeakFrame(greeting))

    # --- pipeline ------------------------------------------------------------------
    def build(self, transport: BaseTransport) -> PipelineWorker:
        stt = make_stt(self.settings, self.sample_rate, self.lang.current)
        tts = make_tts(self.settings, self.sample_rate, self.lang.current)
        llm = make_llm(self.settings)
        for spec in SPECS.values():
            llm.register_function(
                spec.name.value,
                self._handler,
                cancel_on_interruption=spec.name not in STATE_CHANGING,
                timeout_secs=8.0,
            )

        @llm.event_handler("on_function_calls_started")
        async def _filler(service, function_calls) -> None:
            if any(
                ToolName(c.function_name) in FILLER_TOOLS
                for c in function_calls
                if c.function_name in ToolName._value2member_map_
            ):
                text = FILLERS.get(self.lang.current)
                if text is None:  # preview language: only a filler already translated
                    text = self.translator.cached(FILLERS[ReplyLanguage.ENGLISH], self.lang.current)
                if not text:
                    return
                self.guard.add_server_sentence(text)
                self.note_agent_text(text)
                await service.push_frame(TTSSpeakFrame(text, append_to_context=False))

        context = LLMContext(
            messages=[
                {"role": "system", "content": call_note(self.recognised)},
                {"role": "system", "content": VOICE_NOTE},
            ],
            tools=schemas(ToolStage.PUBLIC),
        )
        user_agg, assistant_agg = LLMContextAggregatorPair(
            context,
            user_params=LLMUserAggregatorParams(
                # Barge-in: about a second of caller speech (local VAD) or two
                # transcribed words stops the agent, even during the greeting.
                vad_analyzer=SileroVADAnalyzer(
                    params=VADParams(start_secs=self.settings.barge_in_seconds, stop_secs=0.4)
                ),
                user_turn_strategies=UserTurnStrategies(
                    start=[
                        VADUserTurnStartStrategy(),
                        MinWordsUserTurnStartStrategy(min_words=2, use_interim=True),
                    ],
                    stop=[
                        ExternalUserTurnStopStrategy(timeout=0.3, wait_for_transcript=True),
                        # Fallback: if Sarvam's end-of-speech never arrives, our own VAD and
                        # the transcript end the turn. Observed 14 Dec: a turn stayed open
                        # 15 s, until the caller said "Hello" (AU-20261214-001124).
                        SpeechTimeoutUserTurnStopStrategy(user_speech_timeout=1.0),
                    ],
                ),
                # The first stop strategy to decide ends the turn (the default waits for all).
                user_turn_strategies_params=UserTurnStrategiesParams(stop_mode=StrategyMode.FIRST),
                # Read-backs stay uninterruptible; everything else can be cut off. Words said
                # while a tool runs are dropped, so they cannot start a second reply (observed
                # 14 Dec: an 'okay' during transfer_to_human announced the transfer twice).
                user_mute_strategies=[ReadbackMuteStrategy(self), FunctionCallUserMuteStrategy()],
                user_idle_timeout=15.0,
            ),
        )
        latency = UserBotLatencyObserver()

        @latency.event_handler("on_latency_breakdown")
        async def _breakdown(observer, breakdown) -> None:
            # Where a turn's time went, largest first: labels and durations, no caller words.
            lines = [line.strip() for line in breakdown.turn_contribution_lines(by_cost=True)]
            if lines:
                logger.info("turn time: " + " | ".join(lines[:5]))

        @latency.event_handler("on_latency_measured")
        async def _measured(observer, seconds) -> None:
            self.latencies_ms.append(seconds * 1000)
            self._turn_latency_ms = seconds * 1000
            if self.first_response_ms is None:
                self.first_response_ms = seconds * 1000
            logger.info(f"user -> bot latency {seconds * 1000:.0f} ms")

        pipeline = Pipeline(
            [
                transport.input(),
                KeypadRouter(self),
                stt,
                InputRedaction(self),
                user_agg,
                llm,
                PreSpeechChecks(self),
                tts,
                transport.output(),
                SpeechMonitor(self),
                assistant_agg,
            ]
        )
        self.worker = PipelineWorker(
            pipeline,
            params=PipelineParams(
                audio_in_sample_rate=self.sample_rate,
                audio_out_sample_rate=self.sample_rate,
                enable_metrics=True,
                enable_usage_metrics=True,
            ),
            observers=[latency],
            conversation_id=self.call_id,
            processor_unusable_policy=ProcessorUnusablePolicy.END,
        )
        return self.worker

    async def append_system(self, text: str, run_llm: bool = False) -> None:
        await self.worker.queue_frame(
            LLMMessagesAppendFrame([{"role": "system", "content": text}], run_llm=run_llm)
        )

    async def localise(self, text: str) -> str:
        """A server sentence in the caller's preview language (English if that fails). Applied
        once, where the bank's sentence arrives; speak() plays what it is given."""
        if not text or not is_preview(self.lang.current):
            return text
        return await self.translator.to(text, self.lang.current)

    def _use_language(self) -> None:
        preview = self.lang.preview
        self.guard.use_language(preview.chars if preview else "", preview is not None)

    def take_speech_switch(self) -> tuple[ServiceSettings, ServiceSettings] | None:
        """(speech-to-text, text-to-speech) settings for a language switch, once."""
        switch, self._speech_switch = self._speech_switch, None
        return switch

    async def speak(self, text: str) -> None:
        """A server-written sentence, played verbatim by code."""
        self.guard.add_server_sentence(text)
        self._spoken_this_turn.append(normalise(text))
        self.note_agent_text(text)
        await self.worker.queue_frame(TTSSpeakFrame(text))

    # --- events from processors ------------------------------------------------------
    async def on_caller_words(self, red: Redaction) -> str | None:
        """Returns a language note to add before this utterance, if any."""
        if red.changed:
            await self.bank.event(
                self.call_id,
                "secret.redacted",
                {"count": red.secrets + red.long_numbers, "kinds": red.kinds},
            )
        self.state.last_user_transcript = red.text
        self.state.last_keypad_digit = None
        self._spoken_this_turn = []
        before = self.lang.current
        changed = self.lang.observe(red.text) or self._first_words
        self._first_words = False
        now = self.lang.current
        if now is not before:
            self._use_language()
            if (speech_code(now), voice_for(self.settings, now)) != (
                speech_code(before),
                voice_for(self.settings, before),
            ):
                self._speech_switch = (stt_switch(now), tts_switch(self.settings, now))
                logger.info(f"Call {self.call_id}: speech moves to {now.value}")
            if is_preview(now):  # ready before they are needed
                self._warm_task = asyncio.create_task(
                    self.translator.warm([FILLERS[ReplyLanguage.ENGLISH], FALLBACK_EN], now)
                )
        self.state.detected_language = self.lang.current.value
        self.flush_agent_turn()  # anything the agent said before the caller spoke
        self._post_turn("caller", red.text)
        if changed:
            await self.bank.event(self.call_id, "language.set", {"language": self.lang.current})
            return self.lang.note
        return None

    def already_spoken(self, sentence: str) -> bool:
        """True if the sentence repeats a server sentence played since the caller last spoke."""
        n = normalise(sentence)
        return bool(n) and any(n in s for s in self._spoken_this_turn)

    async def on_keypad(self, digits: str) -> None:
        resp = await self.bank.keypad(self.call_id, digits)
        if resp.say:
            await self.speak(await self.localise(resp.say))
        if resp.auth_level is not None and resp.auth_level > self.state.auth_level:
            await self._raise_level(resp.auth_level, run_llm=bool(resp.accepted))
        elif not resp.accepted:
            await self.append_system(
                f"Keypad entry not accepted ({resp.status}). The caller has been told. If "
                "verification is locked, offer a colleague.",
                run_llm=resp.status == "VERIFICATION_LOCKED",
            )

    async def on_guard_blocked(self, blocked: list, nothing_kept: bool) -> None:
        reasons = sorted({r for _, rs in blocked for r in rs})
        await self.bank.event(
            self.call_id, "guard.blocked", {"count": len(blocked), "reasons": reasons}
        )
        if nothing_kept:
            fallback = fallback_sentence(self.lang.current)
            await self.speak(await self.localise(fallback))
        await self.append_system(REPAIR_NOTE.format(", ".join(reasons)))

    async def _raise_level(self, level: int, run_llm: bool) -> None:
        self.state.auth_level = level
        if level >= 2 and self.state.stage is ToolStage.PUBLIC:
            self.state.stage = ToolStage.VERIFIED
            await self.worker.queue_frame(LLMSetToolsFrame(tools=schemas(ToolStage.VERIFIED)))
            await self.append_system(VERIFIED_NOTE, run_llm=run_llm)

    # --- tools ---------------------------------------------------------------------------
    async def _handler(self, params: FunctionCallParams) -> None:
        started = time.perf_counter()
        try:
            tool = ToolName(params.function_name)
        except ValueError:
            await params.result_callback({"status": "denied", "reason": "UNKNOWN_TOOL"})
            return
        if tool not in {s.name for s in specs_for_stage(self.state.stage)}:
            await params.result_callback({"status": "denied", "reason": "TOOL_NOT_AVAILABLE_NOW"})
            return
        args: dict[str, Any] = dict(params.arguments)
        if tool is ToolName.PREPARE_CARD_ACTION:
            self.state.readback_text, self.state.readback_completed = None, False
        if tool is ToolName.CONFIRM_CARD_ACTION and self.state.pending_id:
            args["pending_id"] = self.state.pending_id

        result = await self.bank.call_tool(self.call_id, tool, args, self.state.evidence())
        if result.say and not _is_readback(tool, result):  # read-backs stay as the bank wrote
            result = result.model_copy(update={"say": await self.localise(result.say)})
        self.guard.add_facts(result.facts)
        for passage in result.data.get("passages", []):
            self.guard.add_passage_text(passage.get("text", ""))

        view = result.model_dump(mode="json", exclude_none=True, exclude={"facts", "simulated"})
        to_speak = result.say
        if tool is ToolName.PREPARE_CARD_ACTION and result.status is ResultStatus.OK:
            self.state.readback_text = result.say
            self.state.pending_id = result.data.get("pending_id")
            self.state.readback_phase = "queued"
        if tool is ToolName.CONFIRM_CARD_ACTION:
            self.state.last_keypad_digit = None
            reason = result.reason.value if result.reason else None
            if reason == "READBACK_INCOMPLETE" and self.state.readback_text:
                to_speak = self.state.readback_text  # play the read-back again, in full
                self.state.readback_phase = "queued"
            if result.status is ResultStatus.OK and result.data.get("done"):
                self.guard.successful_actions += 1
            if result.status is not ResultStatus.NOT_CONFIRMED or reason in (
                "CALLER_DECLINED",
                "PENDING_EXPIRED",
            ):
                self.state.readback_text = None
                self.state.readback_completed = False
        if result.data.get("verified") and self.state.auth_level < 2:
            await self._raise_level(2, run_llm=False)
        if result.data.get("step_up") and self.state.auth_level < 3:
            self.state.auth_level = 3
        if result.data.get("transfer_pending"):
            self.state.transfer_requested = True
        # On the phone, the line moves to a person once 'connecting you' has played.
        moving = (
            tool is ToolName.TRANSFER_TO_HUMAN
            and result.status is ResultStatus.OK
            and bool(result.data.get("transfer_pending"))
            and self.channel in HANDOVER_LINES
        )
        if moving:
            self.state.transfer_phase = "queued"
            self.worker.create_task(self._move_line_anyway(), name="transfer-fallback")
        closing = tool is ToolName.END_CALL and result.status is ResultStatus.OK
        if closing:
            # The server's goodbye is the last thing said; the line drops once it has played.
            self.state.ended, self.state.closing_phase = True, "queued"
            self.worker.create_task(self._hang_up_anyway(), name="hang-up-fallback")

        if to_speak:
            view.pop("say", None)
            view["already_spoken"] = to_speak
            await self.speak(to_speak)
        logger.info(
            f"tool {tool.value} -> {result.status.value} "
            f"in {(time.perf_counter() - started) * 1000:.0f} ms"
        )
        if closing or moving:  # nothing more from the LLM after the goodbye or handover
            await params.result_callback(
                view, properties=FunctionCallResultProperties(run_llm=False)
            )
        else:
            await params.result_callback(view)

    async def move_line(self) -> None:
        """'Connecting you' has played. The bank asks Plivo to transfer the call, then we close
        our audio stream at once: Plivo holds the transfer until the stream has ended, and only
        then fetches the transfer XML and rings the desk. Closing before the transfer request
        would run the answer XML on to <Hangup/>; closing after it is what moves the caller.
        Observed 14 Dec (AU-20261214-001124): waiting for Plivo to close the stream left the
        caller in silence for 30 s, until our fallback closed it and the desk rang."""
        self.state.transfer_phase = "moving"
        reply = await self.bank.transfer_line(self.call_id, self.state.detected_language)
        if reply.moved:
            logger.info(f"Call {self.call_id}: handed to the desk; closing our stream")
            self.state.ended = True
            await self.worker.queue_frame(EndFrame())
            return
        if self.channel is CallChannel.BROWSER:
            logger.info(f"Call {self.call_id}: demo page call; the handoff waits on the desk")
        else:
            logger.warning(f"Call {self.call_id}: transfer failed; telling the caller")
        self.state.transfer_phase, self.state.transfer_requested = None, False
        self.state.ended, self.state.closing_phase = True, "queued"
        self.worker.create_task(self._hang_up_anyway(), name="hang-up-fallback")
        if reply.say:
            await self.speak(await self.localise(reply.say))
        else:  # the bank itself is unreachable: there is no sentence we may say
            await self.worker.queue_frame(EndFrame())

    async def _move_line_anyway(self, after: float = 15.0) -> None:
        """If 'connecting you' never reports finishing, move the line anyway."""
        await asyncio.sleep(after)
        if self.state.transfer_phase in ("queued", "speaking"):
            logger.info(f"Call {self.call_id}: transfer sentence did not finish; moving anyway")
            await self.move_line()

    async def _hang_up_anyway(self, after: float = 15.0) -> None:
        """If the goodbye never reports finishing (lost frame, no audio), end the call anyway."""
        await asyncio.sleep(after)
        if self.worker and not self.worker.has_finished():
            logger.info(f"Call {self.call_id}: closing line did not finish; hanging up")
            await self.worker.queue_frame(EndFrame())
