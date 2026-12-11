# Agent service

The voice side: the Plivo endpoints, the Pipecat pipeline, the speech and LLM services, and our own pipeline processors. It holds no database credentials; its only route to data is the bank service's tool endpoints.

Design: [architecture.md](../../docs/design/architecture.md), [conversation-design.md](../../docs/design/conversation-design.md). API notes and a current code skeleton: [orchestration-pipecat.md](../../docs/research/orchestration-pipecat.md).

## Modules (planned)

| Module | Responsibility |
| --- | --- |
| `server.py` | FastAPI app: Plivo Answer URL (signature check, `CallUUID → From` map), stream WebSocket, status callbacks |
| `bot.py` | Transport-neutral pipeline builder, used by the phone path, the browser client and the eval runner |
| `services.py` | Speech and LLM service construction, settings, failover switchers |
| `tools.py` | Tool definitions for the two stages; handlers that call the bank service and attach turn evidence |
| `processors/keypad_router.py` | Sends keypad digits to the control layer, never to the LLM |
| `processors/input_redaction.py` | Removes spoken secrets before the LLM and logs |
| `processors/pre_speech_checks.py` | Grounded numbers, no unearned success claim, digit and secret checks |
| `processors/normaliser.py` | Spaced digits for identifiers; amount and date formatting for the voice |
| `language.py` | Reply-language tracker |
| `prompts/system.md` | The system prompt, versioned |
| `telemetry.py` | Per-turn stage timings to the interaction record |

## Settings to get right

- Plivo XML: `bidirectional="true"`, `keepCallAlive="true"`, `contentType="audio/x-mulaw;rate=8000"`, followed by a `<Wait>`.
- `PlivoFrameSerializer` with `auto_hang_up=False`; hang up explicitly; for transfers call the Transfer API before closing the stream.
- `SarvamRealtimeSTTService` with `sample_rate=8000` and `endpointing="vad"` on the constructor; `model`, `mode="codemix"` and `stream_type="fast"` in `Settings`.
- `SarvamTTSService` with `sample_rate=8000` on the constructor; `model="bulbul:v4-flash"` and `min_buffer_size=30` in `Settings`.
- `MinWordsUserTurnStartStrategy` as the only start strategy; `ExternalUserTurnStopStrategy` for stop.
- State-changing tool handlers: `cancel_on_interruption=False` with a timeout.
- `PipelineWorker(processor_unusable_policy=ProcessorUnusablePolicy.END)`.

## First tasks

See Day 1 and Day 2, track B, in the [build plan](../../docs/plan/build-plan.md).
