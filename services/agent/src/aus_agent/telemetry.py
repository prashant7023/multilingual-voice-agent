"""Per-turn stage timings: end of speech, transcript, LLM first token, tool, voice first audio.

Phase 5 wires Pipecat's UserBotLatencyObserver and metrics into these records and sends them
to the bank service for the interaction record.
"""

from dataclasses import dataclass, field


@dataclass
class TurnTiming:
    turn: int
    end_of_speech_ms: float | None = None
    stt_ms: float | None = None
    llm_ttfb_ms: float | None = None
    tool_ms: float | None = None
    tts_ttfb_ms: float | None = None
    user_to_bot_ms: float | None = None


@dataclass
class CallTimings:
    turns: list[TurnTiming] = field(default_factory=list)
