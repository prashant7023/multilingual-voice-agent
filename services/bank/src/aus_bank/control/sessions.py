"""Call sessions. A session is bound to one call and at most one customer.

Phase 3 implements the PostgreSQL store. The in-memory store serves unit tests and
the text-mode chat before the database is wired.
"""

from aus_bank.control.context import Session
from aus_shared.api import SessionEndRequest, SessionStartRequest, SessionStartResponse


class PostgresSessionStore:
    def __init__(self, pool) -> None:
        self.pool = pool

    async def get(self, call_id: str) -> Session | None:
        raise NotImplementedError("Phase 3")

    async def start(self, req: SessionStartRequest) -> SessionStartResponse:
        """Create the session and interaction record; recognise the caller by number
        (registered mobile or a demo binding). Returns only whether they were recognised."""
        raise NotImplementedError("Phase 3")

    async def end(self, req: SessionEndRequest) -> None:
        raise NotImplementedError("Phase 3")

    async def raise_level(self, call_id: str, level: int, method: str) -> None:
        raise NotImplementedError("Phase 3")


class InMemorySessionStore:
    """For tests only."""

    def __init__(self) -> None:
        self.sessions: dict[str, Session] = {}

    async def get(self, call_id: str) -> Session | None:
        return self.sessions.get(call_id)

    def put(self, session: Session) -> None:
        self.sessions[session.call_id] = session
