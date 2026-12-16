"""Agent service settings, read from environment variables and the repo-root .env file.

Keys are optional so the service boots without them; a call fails clearly if one is missing.
"""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]


class LLMProvider(StrEnum):
    OPENAI = "openai"
    GOOGLE = "google"  # Gemini; wired in Phase 4


class AgentSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,  # blank keys in .env fall back to defaults
        extra="ignore",
    )

    # Where Plivo reaches us (ngrok in development).
    public_base_url: str = "http://localhost:8000"

    # Phone line
    plivo_auth_id: str = ""
    plivo_auth_token: SecretStr = SecretStr("")

    # Speech
    sarvam_api_key: SecretStr = SecretStr("")
    sarvam_stt_model: str = "saaras:v4"
    sarvam_tts_model: str = "bulbul:v4-flash"
    sarvam_voice: str = "simran_enhi_banking_expressive"  # female: server text uses feminine forms
    sarvam_translate_model: str = "sarvam-translate:v1"  # preview languages (decision 85)
    sarvam_pace: float = 1.1  # 1.0 is Sarvam's normal speed; the first call felt slow at 0.92

    # Turn-taking (phone and browser)
    stt_silence_ms: int = 400  # caller silence that ends a turn (Sarvam server VAD)
    barge_in_seconds: float = 0.8  # caller speech that stops the agent mid-sentence

    # LLM: OpenAI by default; Gemini as the second option (decision 50)
    llm_primary: LLMProvider = LLMProvider.OPENAI
    llm_fallback: LLMProvider | None = None
    openai_api_key: SecretStr = SecretStr("")
    openai_model: str = "gpt-5.6-luna"
    google_api_key: SecretStr = SecretStr("")
    google_model: str = "gemini-3.6-flash"
    google_reasoning_effort: str = "low"  # assumption: lowest Gemini 3 accepts; test with a key

    # Bank service
    bank_service_url: str = "http://localhost:8001"
    agent_service_token: SecretStr = SecretStr("")

    # Behaviour
    demo_mode: bool = True


@lru_cache
def get_settings() -> AgentSettings:
    return AgentSettings()
