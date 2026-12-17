"""Bank service settings, read from environment variables and the repo-root .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]


class BankSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,  # blank keys in .env fall back to defaults
        extra="ignore",
    )

    # Database: Supabase PostgreSQL (Mumbai region), reached through its session pooler.
    # The admin URL (the project's `postgres` user) is used only by migrations; the service
    # runs as the limited `aus_app` role. See .env.example for the URL formats.
    database_admin_url: SecretStr = SecretStr("")
    database_url: SecretStr = SecretStr("")
    database_app_password: SecretStr = SecretStr("")
    database_console_password: SecretStr = SecretStr("")
    db_connect_on_startup: bool = True

    # Agent service authenticates with this shared secret on every call.
    agent_service_token: SecretStr = SecretStr("")

    # Keys for PII at rest. Dev defaults are deliberately obvious.
    pii_encryption_key: SecretStr = SecretStr("")
    pii_hash_key: SecretStr = SecretStr("dev-only-hash-key")
    audit_hash_salt: SecretStr = SecretStr("dev-only-audit-salt")

    # Phone line, used for human transfer.
    plivo_auth_id: str = ""
    plivo_auth_token: SecretStr = SecretStr("")
    plivo_transfer_caller_id: str = ""  # must be a Plivo-rented Indian number
    plivo_inbound_number: str = ""  # used as the caller ID when the line above is blank
    public_base_url: str = ""
    desk_cards_number: str = ""
    desk_general_number: str = ""

    # Behaviour
    demo_mode: bool = True
    allow_unregistered_verification: bool = False
    console_password: SecretStr = SecretStr("")
    console_open: bool = False  # no password at all: the console is open to anyone


@lru_cache
def get_settings() -> BankSettings:
    return BankSettings()
