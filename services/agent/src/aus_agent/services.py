"""Speech and LLM service construction.

Settings follow docs/design/architecture.md ("Turn-taking") and the Pipecat 1.18 rules in
docs/research/orchestration-pipecat.md: constructor-only values (sample_rate, endpointing,
keyterms) go on the constructor; model options go in Settings.
"""

from pipecat.pipeline.llm_switcher import LLMSwitcher
from pipecat.pipeline.service_switcher import ServiceSwitcherStrategyFailover
from pipecat.services.llm_service import LLMService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.sarvam.stt import SarvamRealtimeSTTService
from pipecat.services.sarvam.tts import SarvamTTSService
from pipecat.transcriptions.language import Language

from aus_agent.brain.llm import GEMINI_OPENAI_BASE
from aus_agent.brain.prompt import system_prompt
from aus_agent.config import AgentSettings, LLMProvider

PHONE_SAMPLE_RATE = 8000

# Banking words the speech model should favour (Sarvam allows up to 50; ~10 recommended).
KEYTERMS = [
    "AU Small Finance Bank",
    "Royale",
    "RuPay",
    "debit card",
    "credit card",
    "fixed deposit",
    "EMI",
    "balance",
    "block",
    "e-commerce",
]


class MissingKey(RuntimeError):
    pass


def _key(value, name: str) -> str:
    secret = value.get_secret_value()
    if not secret:
        raise MissingKey(f"{name} is not set in .env")
    return secret


def make_stt(s: AgentSettings, sample_rate: int = PHONE_SAMPLE_RATE) -> SarvamRealtimeSTTService:
    return SarvamRealtimeSTTService(
        api_key=_key(s.sarvam_api_key, "SARVAM_API_KEY"),
        endpointing="vad",
        sample_rate=sample_rate,
        keyterms=KEYTERMS,
        settings=SarvamRealtimeSTTService.Settings(
            model=s.sarvam_stt_model,
            language=Language.HI_IN,
            mode="codemix",
            stream_type="fast",
            silence_duration_ms=s.stt_silence_ms,  # Sarvam default 1000 is far too slow
            min_speech_duration_ms=200,
            threshold=0.7,
        ),
    )


def make_tts(s: AgentSettings, sample_rate: int = PHONE_SAMPLE_RATE) -> SarvamTTSService:
    return SarvamTTSService(
        api_key=_key(s.sarvam_api_key, "SARVAM_API_KEY"),
        sample_rate=sample_rate,  # default is 24000 and ignores the pipeline rate
        settings=SarvamTTSService.Settings(
            model=s.sarvam_tts_model,
            voice=s.sarvam_voice or "simran_enhi_banking_expressive",
            language=Language.HI_IN,
            enable_preprocessing=True,
            pace=s.sarvam_pace,
            min_buffer_size=30,
        ),
    )


def _make_one_llm(s: AgentSettings, provider: LLMProvider) -> LLMService:
    prompt = system_prompt()
    if provider is LLMProvider.GOOGLE:  # Gemini through its OpenAI-compatible endpoint
        return OpenAILLMService(
            api_key=_key(s.google_api_key, "GOOGLE_API_KEY"),
            base_url=GEMINI_OPENAI_BASE,
            settings=OpenAILLMService.Settings(
                model=s.google_model,
                system_instruction=prompt,
                max_completion_tokens=200,
                extra={"reasoning_effort": s.google_reasoning_effort},
            ),
        )
    return OpenAILLMService(
        api_key=_key(s.openai_api_key, "OPENAI_API_KEY"),
        settings=OpenAILLMService.Settings(
            model=s.openai_model,
            system_instruction=prompt,
            max_completion_tokens=200,
            # Function tools on chat completions need reasoning off for the Luna models; the
            # API default (medium) rejects tools. Same setting as the text agent.
            extra={"reasoning_effort": "none"},
        ),
    )


def make_llm(s: AgentSettings) -> LLMService | LLMSwitcher:
    """Primary LLM, wrapped in an automatic failover switcher when a fallback is configured."""
    primary = _make_one_llm(s, s.llm_primary)
    if s.llm_fallback is None or s.llm_fallback is s.llm_primary:
        return primary
    fallback = _make_one_llm(s, s.llm_fallback)
    return LLMSwitcher(llms=[primary, fallback], strategy_type=ServiceSwitcherStrategyFailover)
