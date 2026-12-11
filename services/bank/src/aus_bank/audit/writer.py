"""Audit writers. Events are written at the enforcement point, before and after execution."""

from dataclasses import dataclass, field
from typing import Any, Protocol

from aus_shared.events import Actor, EventType


class AuditWriter(Protocol):
    async def write(
        self, interaction_id: str, *, actor: Actor, type: EventType, **fields: Any
    ) -> None: ...


class PostgresAuditWriter:
    """Appends to audit.events with the next seq and the chained hash. Phase 3."""

    def __init__(self, pool, salt: bytes) -> None:
        self.pool = pool
        self.salt = salt

    async def write(
        self, interaction_id: str, *, actor: Actor, type: EventType, **fields: Any
    ) -> None:
        raise NotImplementedError("Phase 3")


@dataclass
class InMemoryAuditWriter:
    """For tests: keeps events in a list."""

    events: list[dict[str, Any]] = field(default_factory=list)

    async def write(
        self, interaction_id: str, *, actor: Actor, type: EventType, **fields: Any
    ) -> None:
        self.events.append(
            {"interaction_id": interaction_id, "actor": actor, "type": type, **fields}
        )

    def types(self) -> list[EventType]:
        return [e["type"] for e in self.events]
