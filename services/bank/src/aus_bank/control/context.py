"""What a tool handler receives. Handlers never see raw request bodies or the caller number."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING

from aus_shared.api import TurnEvidence
from aus_shared.auth import AuthLevel

if TYPE_CHECKING:
    import asyncpg

    from aus_bank.audit.writer import AuditWriter
    from aus_bank.config import BankSettings
    from aus_bank.control.policy import Policy


@dataclass
class Session:
    """A call's server-side session. Bound to at most one customer."""

    call_id: str
    interaction_id: str
    channel: str
    auth_level: AuthLevel = AuthLevel.L0_ANONYMOUS
    cif_id: str | None = None  # set when recognised; never leaves the control layer
    auth_method: str | None = None
    failed_attempts: int = 0
    reply_language: str | None = None
    expires_at: datetime | None = None


@dataclass
class ToolContext:
    session: Session
    evidence: TurnEvidence
    policy: "Policy"
    settings: "BankSettings"
    audit: "AuditWriter"
    db: "asyncpg.Pool | None" = None
    extras: dict[str, object] = field(default_factory=dict)
