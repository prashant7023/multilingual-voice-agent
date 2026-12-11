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
    ANTHROPIC = "anthropic"
    OPENAI = "openai"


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
    sarvam_voice: str = ""

    # LLM: provider-neutral; the bake-off decides the default (decision 1)
    llm_primary: LLMProvider = LLMProvider.ANTHROPIC
    llm_fallback: LLMProvider | None = None
    anthropic_api_key: SecretStr = SecretStr("")
    anthropic_model: str = "claude-haiku-5-5"
    openai_api_key: SecretStr = SecretStr("")
    openai_model: str = "gpt-5.6-luna"

    # Bank service
    bank_service_url: str = "http://localhost:8001"
    agent_service_token: SecretStr = SecretStr("")

    # Behaviour
    demo_mode: bool = True


@lru_cache
def get_settings() -> AgentSettings:
    return AgentSettings()
