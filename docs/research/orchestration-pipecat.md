# Research: Pipecat today, with Plivo and Sarvam, and the LiveKit comparison

Read from current docs, changelogs and Pipecat main source on 11 December 2026. The code skeleton was assembled from those signatures and has not been run. UNVERIFIED marks anything not confirmed.

Stay on Pipecat, but the draft plan is written against pre-1.3 APIs and needs the corrections at the end. Everything below was read from current docs, changelogs and Pipecat `main` source today. The code skeleton was assembled from those signatures and was not executed.

## 1. Pipecat today

- **Version**: `pipecat-ai` 1.18.0, dated 2026-12-04 in the changelog; Python `>=3.11` ([changelog](https://github.com/pipecat-ai/pipecat/blob/main/CHANGELOG.md), [PyPI](https://pypi.org/project/pipecat-ai/)).
- **1.0.0 (2026-04-14) removals** ([migration guide](https://docs.pipecat.ai/pipecat/migration/migration-1.0)):
  - `OpenAILLMContext` became `LLMContext` plus `LLMContextAggregatorPair`.
  - `PipelineParams.allow_interruptions`, `UserIdleProcessor`, `STTMuteFilter` and `TransportParams.vad_analyzer` moved to fields on `LLMUserAggregatorParams`.
  - `MinWordsInterruptionStrategy` became `MinWordsUserTurnStartStrategy`.
  - The transport path is now `pipecat.transports.websocket.fastapi`.
- **1.3.0 renames**: `PipelineTask` is now `PipelineWorker` (`pipecat.pipeline.worker`) and `PipelineRunner` is now `WorkerRunner` (`pipecat.workers.runner`). Call `runner.add_workers(worker)` and then `runner.run()`. `EndTaskFrame` is now `EndWorkerFrame`. The old names are deprecated aliases ([Your First Agent](https://docs.pipecat.ai/pipecat/learn/your-first-agent)).
- **Settings objects**: `settings=Service.Settings(...)` is universal. The old `model=`, `voice_id=` and `params=InputParams` arguments are deprecated and go in 2.0 ([Service Settings](https://docs.pipecat.ai/pipecat/fundamentals/service-settings)).
- **Tools**: direct functions go in `LLMContext(tools=[fn])`, with `@tool_options` for per-tool behaviour ([Function Calling](https://docs.pipecat.ai/pipecat/learn/function-calling)).
- **Failover**: `ServiceSwitcher` and `ServiceSwitcherStrategyFailover` live in `pipecat.pipeline.service_switcher` ([docs](https://docs.pipecat.ai/api-reference/server/composite-services/service-switcher)).

**The five draft settings**, checked against the [Sarvam guide](https://docs.sarvam.ai/api/integration/pipecat-production-guide) (which requires `pipecat-ai[sarvam]>=1.18`) and source:

| Draft bullet | Verdict |
|---|---|
| STT `saaras:v4`, 8000, `codemix`, `fast` | Valid only on `SarvamRealtimeSTTService` (`pipecat.services.sarvam.stt`). `model`, `mode` and `stream_type` are `Settings` fields; `sample_rate=8000` is a constructor argument. The legacy `SarvamSTTService` has no `stream_type`. |
| `ExternalUserTurnStopStrategy(timeout=0.2–0.3, wait_for_transcript=True)` | Exists in `pipecat.turns.user_stop`; defaults are 0.5 and `True`. Wrap it in `UserTurnStrategies` (`pipecat.turns.user_turn_strategies`). |
| "No Silero on top" | Matches Sarvam's guide. [Pipecat's docs](https://docs.pipecat.ai/api-reference/server/services/stt/sarvam) call a VAD analyzer "required in either endpointing mode"; Sarvam says that under `endpointing="vad"` it only feeds the STT TTFB metric. UNVERIFIED: whether `UserBotLatencyObserver` still reports without one. |
| `MinWordsUserTurnStartStrategy(min_words=2)` | Exists in `pipecat.turns.user_start`, signature `(*, min_words, use_interim=True)`. It must be the only start strategy; an `ExternalUserTurnStartStrategy` ahead of it makes it dead code. Sarvam's example uses 3. |
| `processor_unusable_policy=END` | It is `PipelineWorker(processor_unusable_policy=ProcessorUnusablePolicy.END)`, from `pipecat.pipeline.worker`. The default is `CONTINUE`. |
| "Bare constructor args silently ignored" | Half right. The realtime STT raises `TypeError`; TTS and legacy STT log a warning and ignore. Constructor-only values placed in `Settings` also raise `TypeError`. |

## 2. Pipecat + Plivo

- **Flow**: the Answer URL returns `<Stream bidirectional="true" keepCallAlive="true" contentType="audio/x-mulaw;rate=8000">wss://…/ws</Stream>`. Plivo then opens the WebSocket, and you wire `PlivoFrameSerializer` (`pipecat.serializers.plivo`) into `FastAPIWebsocketTransport` ([guide](https://docs.pipecat.ai/pipecat/telephony/plivo-websockets), [official example](https://github.com/pipecat-ai/pipecat-examples/tree/main/plivo-chatbot/inbound)).
- **Caller identity**: Plivo's `start` event carries only `callId`, `streamId`, `accountId` and `extra_headers` ([protocol reference](https://plivo.com/docs/voice-agents/audio-streaming/concepts/audio-streaming-reference)). `parse_telephony_websocket` (`pipecat.runner.utils`) returns only `stream_id` and `call_id` for Plivo. `From`, `To` and `CallUUID` arrive at the Answer URL, so store them server-side keyed by CallUUID. The example passes them base64 in the query string, which I would avoid for banking.
- **DTMF**: `dtmf` events become `InputDTMFFrame`. `DTMFAggregator` (`pipecat.processors.aggregators.dtmf_aggregator`) turns digits into a finalized `TranscriptionFrame` ([docs](https://docs.pipecat.ai/api-reference/server/utilities/dtmf-aggregator)).
- **Hang-up**: `auto_hang_up=True` (the default) sends a REST `DELETE` on the call at `EndFrame`/`CancelFrame`, and needs `call_id`, `auth_id` and `auth_token` ([serializer docs](https://docs.pipecat.ai/api-reference/server/services/serializers/plivo)).
- **Transfer**: `POST /v1/Account/{auth_id}/Call/{uuid}/` with `legs=aleg` and an `aleg_url` that returns `<Dial><Number>`. With `keepCallAlive="true"` the transfer XML runs only after the WebSocket closes, so trigger the transfer first, then end the pipeline with `auto_hang_up=False`. Plivo also suggests `<Wait length="30"/>` after `<Stream>` ([DID forward](https://plivo.com/docs/voice/use-cases/transfer-to-human-agent/did-forward), [Transfer API](https://www.plivo.com/docs/voice/api/call/transfer-a-call)).
- **Pitfalls**:
  - The serializer hardcodes µ-law, so the XML `contentType` must be µ-law 8000; set both `PipelineParams` rates to 8000.
  - Plivo chunks are about 20 ms; the transport paces output itself.
  - Interruptions send `clearAudio`. `checkpoint`, `playedStream` and `clearedAudio` are not implemented in the serializer (read from source).
  - Open bugs: `clearAudio` cuts `TTSSpeakFrame(interruptible=False)` speech ([#7127](https://github.com/pipecat-ai/pipecat/issues/7127)); auto hang-up is skipped once the socket is closed ([#6440](https://github.com/pipecat-ai/pipecat/issues/6440)).
  - Plivo's own Sarvam+Pipecat page uses stale imports ([page](https://plivo.com/docs/voice-agents/audio-streaming/integration-guides/pipecat/sarvam-openai)); don't copy it.

## 3. Pipecat + Sarvam

- **STT classes** (`pipecat.services.sarvam.stt`): `SarvamRealtimeSTTService` is the recommended one. `SarvamSTTService` is legacy and `SarvamHttpSTTService` is segmented REST.
- **Realtime STT behaviour**: models are `saaras:v4` (default since 1.17) and `saaras:v3-realtime` (beta-gated). It accepts 8000 or 16000 Hz and emits interim transcripts.
- **Server VAD**: with `endpointing="vad"` it emits `ProposedUserStartedSpeakingFrame` / `ProposedUserStoppedSpeakingFrame` and auto-requests External strategies.
- **Language detection**: `language=None` detects per utterance and sets `TranscriptionFrame.language`.
- **VAD tuning**: `silence_duration_ms`, `threshold` and `min_speech_duration_ms` apply only at connect, not mid-call (Sarvam guide).
- **TTS** (`pipecat.services.sarvam.tts`): `SarvamTTSService` streams over WebSocket; `SarvamHttpTTSService` does not. Models are `bulbul:v3` (default) and `bulbul:v4-flash`, with separate voice catalogues. Pass `sample_rate=8000` on the constructor (default 24000, and `audio_out_sample_rate` is ignored) and `min_buffer_size=30` ([TTS docs](https://docs.pipecat.ai/api-reference/server/services/tts/sarvam)).
- **Open issues**:
  - [#6769](https://github.com/pipecat-ai/pipecat/issues/6769): Sarvam TTS reconnects inside the interruption, so the bot talks about 300 ms past barge-in and a queued reply can survive.
  - [#6000](https://github.com/pipecat-ai/pipecat/issues/6000): legacy `SarvamSTTService` never reconnects after a drop. Use the realtime service.

## 4. Turn-taking

- **Options**: the default is Silero VAD plus `TurnAnalyzerUserTurnStopStrategy(LocalSmartTurnAnalyzerV3)`. Alternatives are `SpeechTimeoutUserTurnStopStrategy`, External (STT-driven) strategies, and `FilterIncompleteUserTurnStrategies` / `ClassifierUserTurnStrategies` ([Speech Input](https://docs.pipecat.ai/pipecat/learn/speech-input)).
- **Mute strategies** (`pipecat.turns.user_mute`): `MuteUntilFirstBotCompleteUserMuteStrategy`, `FirstSpeechUserMuteStrategy`, `FunctionCallUserMuteStrategy`, `AlwaysUserMuteStrategy` ([docs](https://docs.pipecat.ai/api-reference/server/utilities/turn-management/user-mute-strategies)).
- **Smart Turn**: v3.2 supports 23 languages including Hindi, Bengali and Marathi, but not Tamil or Telugu. It takes 16 kHz input, and Pipecat resamples 8 kHz for it. Hinglish and noisy-telephony accuracy is UNVERIFIED ([repo](https://github.com/pipecat-ai/smart-turn)).
- **Recommendation**: use Sarvam server VAD with External stop and word-gated barge-in, as Sarvam advises. If it cuts callers off mid-number, the fallback is `endpointing="manual"` with Silero and Smart Turn. For noise, use input filters (Krisp VIVA, RNNoise) rather than VAD thresholds.

## 5. Structured conversations

- **Flows**: now built in as `pipecat.flows` since 1.5.0; the standalone `pipecat-ai-flows` repo is archived. Each node carries its messages and only its own functions, plus `global_functions`. Context strategies are `APPEND` and `RESET`. Actions include `tts_say` and `end_conversation`. It is created with `FlowManager(worker=, llm=, context_aggregator=)` ([intro](https://docs.pipecat.ai/pipecat/flows/introduction), [migration](https://docs.pipecat.ai/pipecat/migration/flows)).
- **Fit**: good for auth → intent → confirm → act → close with four or five programmatic nodes, with transfer and cancel as global functions. Treat per-node tool visibility as an accuracy aid, not a security control; your control layer must still gate every call. The lighter alternative is one prompt plus `LLMSetToolsFrame` on auth-state changes.
- **Filler speech**: the LLM service has an `on_function_calls_started` event (in source, not in the guide); queue a `TTSSpeakFrame` from it.
- **Interrupted tools**: direct functions are cancelled on user interruption by default. Money-moving tools need `@tool_options(cancel_on_interruption=False, timeout_secs=…)`.
- **Idle users**: `user_idle_timeout` plus the `on_user_turn_idle` event ([docs](https://docs.pipecat.ai/pipecat/fundamentals/detecting-user-idle)).
- **Ending**: push `EndWorkerFrame` from inside, or `worker.queue_frame(EndFrame())` from outside; use `on_pipeline_finished` for the audit flush ([termination](https://docs.pipecat.ai/pipecat/learn/pipeline-termination)).

## 6. Observability and testing

- **Metrics**: `PipelineParams(enable_metrics=True, enable_usage_metrics=True)` with `MetricsLogObserver` gives per-service TTFB ([Metrics](https://docs.pipecat.ai/pipecat/fundamentals/metrics)).
- **Latency**: `UserBotLatencyObserver` (`pipecat.observers.user_bot_latency_observer`) emits `on_latency_measured` and `on_latency_breakdown` ([docs](https://docs.pipecat.ai/api-reference/server/utilities/observers/user-bot-latency-observer)).
- **Tracing**: install `pipecat-ai[tracing]`, call `setup_tracing`, and pass `PipelineWorker(enable_tracing=True, conversation_id=…)`. Langfuse works through the OTLP HTTP exporter ([docs](https://docs.pipecat.ai/api-reference/server/utilities/opentelemetry), [example](https://github.com/pipecat-ai/pipecat-examples/tree/main/open-telemetry/langfuse)).
- **Transcripts and audio**: transcripts come from the `on_user_turn_stopped` / `on_assistant_turn_stopped` events; recording uses `AudioBufferProcessor` ([docs](https://docs.pipecat.ai/pipecat/fundamentals/recording-audio)).
- **Debuggers**: [Whisker](https://github.com/pipecat-ai/whisker) (`pipecat-ai-whisker`) and [Tail](https://github.com/pipecat-ai/tail).
- **Evals**: official Pipecat Evals runs with `pipecat eval run x.yaml`. Scripted scenarios assert `function_call`, `text_contains`, `within_ms` and DTMF; simulated scenarios use a persona and goal; both run in text or audio mode. It requires a bot built on `create_transport()` ([overview](https://docs.pipecat.ai/pipecat/evals/overview)).

## 7. Browser demo

- Write the bot as `bot(runner_args)` with `create_transport(runner_args, {"webrtc": …, "plivo": …})`. Then `uv run bot.py` (`pipecat-ai[runner]`) serves the prebuilt UI at `localhost:7860/client` over `SmallWebRTCTransport`. The same file takes Plivo (`-t plivo -x host`) and evals ([Running Bots Locally](https://docs.pipecat.ai/pipecat/deployment/running-bots-locally)).
- The runner is dev-only. Stage Wi-Fi needs TURN (`--ice-servers`) and HTTPS ([SmallWebRTC docs](https://docs.pipecat.ai/api-reference/server/services/transport/small-webrtc)).
- For a custom UI use Pipecat UI, a shadcn registry that replaces Voice UI Kit ([docs](https://docs.pipecat.ai/client/pipecat-ui)).

## 8. LiveKit Agents (short)

- **Version**: `livekit-agents` 1.9.2, released 2026-12-10 ([releases](https://github.com/livekit/agents/releases)).
- **Plivo**: an inbound Zentrunk SIP trunk points at the LiveKit SIP endpoint (`;transport=tcp`, with an `india` region-pinned endpoint), plus an inbound trunk and dispatch rule on the LiveKit side ([setup](https://docs.livekit.io/telephony/start/providers/plivo), [region pinning](https://docs.livekit.io/telephony/features/region-pinning)).
- **Turn detector**: 14 languages including Hindi. The full `v1` model runs on LiveKit Inference; `v1-mini` runs locally ([docs](https://docs.livekit.io/agents/logic/turns/turn-detector)).
- **Sarvam plugin**: `STTRealtime` is fixed to `saaras:v3-realtime` and `STT` uses `saaras:v4`; TTS documents `bulbul:v3` (v4-flash support UNVERIFIED) ([docs](https://docs.livekit.io/agents/models/stt/sarvam)).
- **Testing**: unit tests, a CLI debugger and Agent Simulations ([docs](https://docs.livekit.io/testing/overview)).
- **Verdict**: Pipecat is still the better choice here. Plivo's stream path needs no SIP re-plumbing, Sarvam's newest realtime model and guide target Pipecat 1.18, DTMF and hang-up are native, and evals are now built in.
- **What would make me switch**: needing warm transfer or SIP REFER as first-class features, a requirement for managed hosting with India SIP, or the Sarvam TTS barge-in bug (#6769) proving unfixable for your demo.

## 9. Deployment

- **Host**: a container or VM in AWS ap-south-1 running your FastAPI app (Answer URL plus `/ws`) behind TLS. Plivo needs public `https` and `wss`; use ngrok in dev.
- **Concurrency**: the docs recommend a per-session process in production ([docs](https://docs.pipecat.ai/pipecat/deployment/running-bots-in-production)). The official Plivo example runs each call as an asyncio task in one process, which is fine for a demo.
- **Pipecat Cloud**: has `ap-south` (Mumbai), at `wss://ap-south.api.pipecat.daily.co/ws/plivo` ([regions](https://docs.pipecat.ai/pipecat-cloud/guides/regions)).
- **Fly.io**: its regions page lists no Mumbai region today; the nearest is Singapore ([regions](https://fly.io/docs/reference/regions/)).
- **Webhook security**: validate Plivo signatures ([doc](https://plivo.com/docs/voice/concepts/signature-validation); I did not read it, so details are UNVERIFIED).

## Code skeleton (pipecat-ai 1.18; not executed)

```python
import os
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import Response
from pipecat.frames.frames import TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker, ProcessorUnusablePolicy
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair, LLMUserAggregatorParams)
from pipecat.runner.utils import parse_telephony_websocket
from pipecat.serializers.plivo import PlivoFrameSerializer
from pipecat.services.llm_service import FunctionCallParams
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.sarvam.stt import SarvamRealtimeSTTService
from pipecat.services.sarvam.tts import SarvamTTSService
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.turns.user_mute import MuteUntilFirstBotCompleteUserMuteStrategy
from pipecat.turns.user_start import MinWordsUserTurnStartStrategy
from pipecat.turns.user_stop import ExternalUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.workers.runner import WorkerRunner

app = FastAPI()
CALLS: dict[str, dict] = {}  # CallUUID -> caller info (use Redis in production)

@app.api_route("/answer", methods=["GET", "POST"])
async def answer(request: Request):  # TODO: validate Plivo signature
    p = dict(request.query_params) or dict(await request.form())
    CALLS[p["CallUUID"]] = {"from": p.get("From"), "to": p.get("To")}
    xml = f"""<?xml version="1.0" encoding="UTF-8"?><Response>
<Stream bidirectional="true" keepCallAlive="true" contentType="audio/x-mulaw;rate=8000">wss://{request.headers["host"]}/ws</Stream>
</Response>"""
    return Response(xml, media_type="application/xml")

@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    _, call = await parse_telephony_websocket(websocket)  # Plivo: stream_id, call_id only
    caller = CALLS.pop(call["call_id"], {})
    transport = FastAPIWebsocketTransport(websocket=websocket, params=FastAPIWebsocketParams(
        audio_in_enabled=True, audio_out_enabled=True, add_wav_header=False,
        serializer=PlivoFrameSerializer(
            stream_id=call["stream_id"], call_id=call["call_id"],
            auth_id=os.environ["PLIVO_AUTH_ID"], auth_token=os.environ["PLIVO_AUTH_TOKEN"])))

    stt = SarvamRealtimeSTTService(
        api_key=os.environ["SARVAM_API_KEY"], endpointing="vad", sample_rate=8000,
        settings=SarvamRealtimeSTTService.Settings(
            model="saaras:v4", language=None, mode="codemix", stream_type="fast"))
    tts = SarvamTTSService(
        api_key=os.environ["SARVAM_API_KEY"], sample_rate=8000,
        settings=SarvamTTSService.Settings(
            model="bulbul:v4-flash", voice=os.environ["SARVAM_VOICE"],  # a v4-flash persona ID
            language="hi-IN", min_buffer_size=30))
    llm = OpenAILLMService(
        api_key=os.environ["LLM_API_KEY"], base_url=os.environ["LLM_BASE_URL"],
        settings=OpenAILLMService.Settings(
            model=os.environ["LLM_MODEL"],
            system_instruction="You are a bank phone agent. Short spoken replies."))

    async def get_balance(params: FunctionCallParams, account_last4: str):
        """Get the balance of the caller's account.

        Args:
            account_last4 (str): Last four digits of the account number.
        """
        # Call your control layer here: authn/authz/audit keyed on caller["from"].
        await params.result_callback({"status": "denied", "reason": "not_authenticated"})

    context = LLMContext(tools=[get_balance])  # direct functions auto-register
    user_agg, assistant_agg = LLMContextAggregatorPair(context, user_params=LLMUserAggregatorParams(
        user_turn_strategies=UserTurnStrategies(
            start=[MinWordsUserTurnStartStrategy(min_words=2, use_interim=True)],
            stop=[ExternalUserTurnStopStrategy(timeout=0.3, wait_for_transcript=True)]),
        user_mute_strategies=[MuteUntilFirstBotCompleteUserMuteStrategy()],
        user_idle_timeout=12.0, user_turn_stop_timeout=3.0))

    worker = PipelineWorker(
        Pipeline([transport.input(), stt, user_agg, llm, tts, transport.output(), assistant_agg]),
        params=PipelineParams(audio_in_sample_rate=8000, audio_out_sample_rate=8000,
                              enable_metrics=True, enable_usage_metrics=True),
        processor_unusable_policy=ProcessorUnusablePolicy.END)
    runner = WorkerRunner(handle_sigint=False)

    @llm.event_handler("on_function_calls_started")
    async def filler(service, function_calls):
        await worker.queue_frame(TTSSpeakFrame("Ek second, main check kar rahi hoon."))

    @transport.event_handler("on_client_connected")
    async def greet(transport, client):
        await worker.queue_frame(TTSSpeakFrame("Namaste, main aapki kaise madad kar sakti hoon?"))

    @transport.event_handler("on_client_disconnected")
    async def bye(transport, client):
        await runner.cancel()

    await runner.add_workers(worker)
    await runner.run()
```

UNVERIFIED in the skeleton: whether `TTSSpeakFrame` text is appended to the LLM context, and the `SARVAM_VOICE` value, which must be a valid v4-flash persona ID from Sarvam's voices guide.

## Corrections to the draft plan

1. **"Bare constructor arguments are silently ignored" is wrong as stated.** `SarvamRealtimeSTTService` raises `TypeError`, while TTS and legacy STT warn and ignore. `sample_rate`, `endpointing`, `keyterms`, `should_interrupt` and `ttfs_p99_latency` must be constructor arguments, not `Settings` fields.
2. **`stream_type="fast"` exists only on `SarvamRealtimeSTTService`.** The plan must name that class, not `SarvamSTTService`.
3. **`processor_unusable_policy=END` is `ProcessorUnusablePolicy.END` on `PipelineWorker`.** `PipelineTask` and `PipelineRunner` are deprecated aliases since 1.3.0.
4. **`MinWordsUserTurnStartStrategy` must be the sole start strategy.** Sarvam's example uses `min_words=3, use_interim=True`; they describe 2–3 as the range.
5. **"No Silero" conflicts with Pipecat's own docs.** Dropping it costs the STT TTFB metric; that is acceptable if you choose it knowingly.
6. **Set Sarvam TTS `sample_rate=8000` explicitly.** The default is 24000, `PipelineParams.audio_out_sample_rate` does not affect it, and it cannot emit µ-law.
7. **Set TTS `model="bulbul:v4-flash"` and `min_buffer_size=30`.** The Pipecat default is `bulbul:v3` with 50.
8. **`UserIdleProcessor` and `PipelineParams.allow_interruptions` no longer exist.** The latter is silently ignored. Use `user_idle_timeout` and turn strategies.
9. **Fly.io has no Mumbai region.** Use ap-south-1 or Pipecat Cloud `ap-south`.
10. **Plivo does not send the caller number over the WebSocket.** Capture `From` at the Answer URL.
11. **Transfer requires closing the WebSocket without auto hang-up.** Tools that move money need `cancel_on_interruption=False`.
12. **Voice UI Kit is superseded by Pipecat UI, and Flows is now `pipecat.flows`.**
