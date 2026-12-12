"""The voice pipeline, built the same way for every channel (phone, browser, evals).

transport in -> KeypadRouter -> STT -> InputRedaction -> user aggregator -> LLM
  -> PreSpeechChecks -> Normaliser -> TTS -> transport out -> assistant aggregator
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from loguru import logger
from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker, ProcessorUnusablePolicy
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.services.llm_service import FunctionCallParams
from pipecat.transports.base_transport import BaseTransport
from pipecat.turns.user_mute import MuteUntilFirstBotCompleteUserMuteStrategy
from pipecat.turns.user_start import MinWordsUserTurnStartStrategy
from pipecat.turns.user_stop import ExternalUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies

from aus_agent.bank_client import BankClient
from aus_agent.config import AgentSettings
from aus_agent.processors.input_redaction import InputRedaction
from aus_agent.processors.keypad_router import KeypadRouter
from aus_agent.processors.normaliser import Normaliser
from aus_agent.processors.pre_speech_checks import PreSpeechChecks
from aus_agent.services import PHONE_SAMPLE_RATE, make_llm, make_stt, make_tts
from aus_agent.tools import SPECS, ToolSpec, specs_for_stage
from aus_agent.turn_state import TurnState
from aus_shared.events import CallChannel
from aus_shared.tools import ToolName, ToolStage

# Tools that change bank state must finish even if the caller interrupts.
STATE_CHANGING = {ToolName.CONFIRM_CARD_ACTION, ToolName.TRANSFER_TO_HUMAN}


@dataclass
class CallContext:
    call_id: str
    caller_number: str | None
    channel: CallChannel


def function_schemas(stage: ToolStage) -> list[FunctionSchema]:
    return [
        FunctionSchema(
            name=spec.name.value,
            description=spec.description,
            properties=spec.properties,
            required=list(spec.required),
        )
        for spec in specs_for_stage(stage)
    ]


def make_tool_handler(
    spec: ToolSpec, state: TurnState, bank: BankClient
) -> Callable[[FunctionCallParams], Awaitable[None]]:
    async def handler(params: FunctionCallParams) -> None:
        result = await bank.call_tool(
            state.call_id, spec.name, dict(params.arguments), state.evidence()
        )
        # Phase 5: feed result.facts and result.say to the pre-speech checks
        # Phase 4: on auth.passed switch the tool list to the verified stage
        await params.result_callback(result.model_dump(mode="json", exclude_none=True))

    return handler


def build_worker(
    transport: BaseTransport, call: CallContext, settings: AgentSettings, bank: BankClient
) -> PipelineWorker:
    state = TurnState(call_id=call.call_id)
    stt, llm, tts = make_stt(settings), make_llm(settings), make_tts(settings)

    # Register every tool's handler once; the LLM only sees the current stage's list.
    for spec in SPECS.values():
        llm.register_function(
            spec.name.value,
            make_tool_handler(spec, state, bank),
            cancel_on_interruption=spec.name not in STATE_CHANGING,
            timeout_secs=5.0,
        )

    context = LLMContext(tools=ToolsSchema(standard_tools=function_schemas(ToolStage.PUBLIC)))
    user_agg, assistant_agg = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            user_turn_strategies=UserTurnStrategies(
                start=[MinWordsUserTurnStartStrategy(min_words=2, use_interim=True)],
                stop=[ExternalUserTurnStopStrategy(timeout=0.3, wait_for_transcript=True)],
            ),
            user_mute_strategies=[MuteUntilFirstBotCompleteUserMuteStrategy()],
            user_idle_timeout=12.0,
        ),
    )

    pipeline = Pipeline(
        [
            transport.input(),
            KeypadRouter(state),
            stt,
            InputRedaction(state),
            user_agg,
            llm,
            PreSpeechChecks(state),
            Normaliser(),
            tts,
            transport.output(),
            assistant_agg,
        ]
    )
    logger.info(f"Pipeline built for call {call.call_id} on {call.channel}")
    return PipelineWorker(
        pipeline,
        params=PipelineParams(
            audio_in_sample_rate=PHONE_SAMPLE_RATE,
            audio_out_sample_rate=PHONE_SAMPLE_RATE,
            enable_metrics=True,
            enable_usage_metrics=True,
        ),
        conversation_id=call.call_id,
        processor_unusable_policy=ProcessorUnusablePolicy.END,  # dead STT ends the call
    )
