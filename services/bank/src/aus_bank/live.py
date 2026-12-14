"""In-process feed for the console's live call page.

The audit writer and the turn writer publish here after a row is stored, so the console only
ever sees what is in the database, in the same masked form. One bank process, one bus: the
console must talk to the same bank service the agent uses.
"""

import asyncio
import contextlib
from collections.abc import AsyncIterator
from typing import Any

QUEUE_SIZE = 500  # a slow browser drops old events rather than slowing the call down


class LiveBus:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue] = set()

    def publish(self, event: dict[str, Any]) -> None:
        for q in list(self._subscribers):
            if q.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    q.get_nowait()
            q.put_nowait(event)

    @contextlib.asynccontextmanager
    async def subscribe(self) -> AsyncIterator[asyncio.Queue]:
        q: asyncio.Queue = asyncio.Queue(QUEUE_SIZE)
        self._subscribers.add(q)
        try:
            yield q
        finally:
            self._subscribers.discard(q)

    @property
    def listeners(self) -> int:
        return len(self._subscribers)


# Fields of an audit event the console may see. Hashes stay in the database.
EVENT_FIELDS = ("seq", "ts", "actor", "type", "tool", "args_masked", "decision", "reason",
                "auth_level", "result_summary", "latency_ms", "error")  # fmt: skip


def event_view(e: dict[str, Any]) -> dict[str, Any]:
    out = {k: e.get(k) for k in EVENT_FIELDS if e.get(k) is not None}
    if "ts" in out and hasattr(out["ts"], "isoformat"):
        out["ts"] = out["ts"].isoformat()
    return out
