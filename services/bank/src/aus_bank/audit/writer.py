"""Audit writers. Events are written at the enforcement point, before and after execution.

The PostgreSQL writer appends hash-chained rows to audit.events. Several events from one
step go in one round trip (`write_many`), and each interaction's chain tail is cached, so a
tool call costs two audit round trips, not four (decision 44).
"""

import asyncio
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any, Protocol

from aus_bank.audit.chain import link_hash
from aus_bank.live import LiveBus, event_view
from aus_shared.events import Actor, EventType

EventFields = dict[str, Any]


class AuditWriter(Protocol):
    async def write(
        self, interaction_id: str, *, actor: Actor, type: EventType, **fields: Any
    ) -> None: ...

    async def write_many(self, interaction_id: str, events: list[EventFields]) -> None: ...


def _plain(value: Any) -> Any:
    """Enums to their values, recursively, so events hash and store the same way."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


INSERT_SQL = """
INSERT INTO audit.events (interaction_id, seq, ts, actor, type, tool, args_masked, decision,
                          reason, auth_level, result_summary, latency_ms, error, prev_hash, hash)
VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8, $9, $10, $11::jsonb, $12, $13, $14, $15)
"""


class PostgresAuditWriter:
    def __init__(self, pool, salt: bytes, bus: "LiveBus | None" = None) -> None:
        self.pool = pool
        self.salt = salt
        self.bus = bus  # the console's live feed; told only after the rows are stored
        self._tails: dict[str, tuple[int, bytes | None]] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._pending: dict[str, set[asyncio.Task]] = {}

    async def write(
        self, interaction_id: str, *, actor: Actor, type: EventType, **fields: Any
    ) -> None:
        await self.write_many(interaction_id, [{"actor": actor, "type": type, **fields}])

    async def write_many(self, interaction_id: str, events: list[EventFields]) -> None:
        lock = self._locks.setdefault(interaction_id, asyncio.Lock())
        async with lock, self.pool.acquire() as conn:
            seq, prev = self._tails.get(interaction_id) or await self._load_tail(
                conn, interaction_id
            )
            rows, stored = [], []
            for raw in events:
                seq += 1
                e = _plain(raw) | {
                    "interaction_id": interaction_id,
                    "seq": seq,
                    "ts": datetime.now(UTC),
                }
                h = link_hash(self.salt, prev, e)
                rows.append(
                    (
                        interaction_id, seq, e["ts"], e["actor"], e["type"], e.get("tool"),
                        _json(e.get("args_masked")), e.get("decision"), e.get("reason"),
                        e.get("auth_level"), _json(e.get("result_summary")),
                        e.get("latency_ms"), e.get("error"), prev, h,
                    )
                )  # fmt: skip
                prev = h
                stored.append(e)
            await conn.executemany(INSERT_SQL, rows)
            self._tails[interaction_id] = (seq, prev)
        if self.bus:
            for e in stored:
                self.bus.publish({"kind": "event", "interaction_id": interaction_id,
                                  **event_view(e)})  # fmt: skip

    async def _load_tail(self, conn, interaction_id: str) -> tuple[int, bytes | None]:
        row = await conn.fetchrow(
            "SELECT seq, hash FROM audit.events WHERE interaction_id = $1"
            " ORDER BY seq DESC LIMIT 1",
            interaction_id,
        )
        return (row["seq"], bytes(row["hash"])) if row else (0, None)

    def write_later(
        self, interaction_id: str, *, actor: Actor, type: EventType, **fields: Any
    ) -> None:
        """Queue an event recorded *after* something ran, without delaying the reply.

        Order is kept: writes for one interaction take its lock in FIFO order. `drain` waits
        for them, and the call's record is closed only after draining. Events that must exist
        *before* execution are always written with `write`/`write_many`, never here.
        """
        task = asyncio.create_task(
            self.write_many(interaction_id, [{"actor": actor, "type": type, **fields}])
        )
        self._pending.setdefault(interaction_id, set()).add(task)
        task.add_done_callback(lambda t: self._pending.get(interaction_id, set()).discard(t))

    async def drain(self, interaction_id: str | None = None) -> None:
        """Wait for queued events of one interaction, or of all of them."""
        ids = [interaction_id] if interaction_id else list(self._pending)
        tasks = [t for i in ids for t in self._pending.get(i, set())]
        if tasks:
            await asyncio.gather(*tasks)

    def forget(self, interaction_id: str) -> None:
        """Drop the cached tail when a call ends (after `drain`)."""
        self._tails.pop(interaction_id, None)
        self._locks.pop(interaction_id, None)
        self._pending.pop(interaction_id, None)


def _json(value: Any) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False, default=str)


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

    async def write_many(self, interaction_id: str, events: list[EventFields]) -> None:
        for e in events:
            self.events.append({"interaction_id": interaction_id, **e})

    def types(self) -> list[EventType]:
        return [e["type"] for e in self.events]
