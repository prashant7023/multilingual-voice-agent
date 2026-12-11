"""CallUUID -> caller details, captured at the Answer URL.

Plivo's stream `start` event carries no phone number (docs/research/telephony.md), so the
Answer URL handler records it here and the WebSocket handler looks it up by call ID.
In-memory with a TTL: enough for one process. Swap for Redis if calls spread over processes.
"""

import time
from dataclasses import dataclass, field


@dataclass
class CallInfo:
    call_uuid: str
    caller_number: str | None
    called_number: str | None
    created_at: float = field(default_factory=time.monotonic)


class CallRegistry:
    def __init__(self, ttl_seconds: float = 120.0) -> None:
        self.ttl = ttl_seconds
        self._calls: dict[str, CallInfo] = {}

    def put(self, info: CallInfo) -> None:
        self._evict()
        self._calls[info.call_uuid] = info

    def pop(self, call_uuid: str) -> CallInfo | None:
        self._evict()
        return self._calls.pop(call_uuid, None)

    def _evict(self) -> None:
        cutoff = time.monotonic() - self.ttl
        for key in [k for k, v in self._calls.items() if v.created_at < cutoff]:
            del self._calls[key]


registry = CallRegistry()
