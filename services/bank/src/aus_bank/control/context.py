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
    from aus_bank.control.sessions import SessionStoreFull
    from aus_bank.knowledge.store import KnowledgeStore
    from aus_bank.security.pii import PiiKeys


@dataclass
class Session:
    """A call's server-side session. Bound to at most one customer."""

    call_id: str
    interaction_id: str
    channel: str
    auth_level: AuthLevel = AuthLevel.L0_ANONYMOUS
    cif_id: str | None = None  # set when recognised; never leaves the control layer
    first_name: str | None = None
    auth_method: str | None = None
    failed_attempts: int = 0
    reply_language: str | None = None
    awaiting: str | None = None  # 'verification' or 'otp' while the keypad is expected
    disposition: str | None = None
    expires_at: datetime | None = None

    @property
    def recognised(self) -> bool:
        return self.cif_id is not None


@dataclass
class ToolContext:
    session: Session
    evidence: TurnEvidence
    policy: "Policy"
    settings: "BankSettings"
    audit: "AuditWriter"
    db: "asyncpg.Pool | None" = None
    sessions: "SessionStoreFull | None" = None
    knowledge: "KnowledgeStore | None" = None
    keys: "PiiKeys | None" = None
    extras: dict[str, object] = field(default_factory=dict)

    @property
    def hindi(self) -> bool:
        """Server-written sentences follow the caller's language (Hindi or Hinglish -> Hindi)."""
        lang = (self.evidence.detected_language or self.session.reply_language or "").lower()
        return lang.startswith("hi")
