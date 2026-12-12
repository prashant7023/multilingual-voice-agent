"""SHA-256 hash chain over canonical JSON events.

hash_n = SHA-256(salt || prev_hash || canonical_json(event_n))

Any edit, insertion, reordering or deletion breaks every later hash, which `verify_chain`
detects. The salt is a server secret, so a forger cannot recompute a valid chain.
"""

import hashlib
import json
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any

# The fields that are hashed, in a fixed set. Stored rows carry exactly these.
HASHED_FIELDS = (
    "interaction_id", "seq", "ts", "actor", "type", "tool", "args_masked", "decision",
    "reason", "auth_level", "result_summary", "latency_ms", "error",
)  # fmt: skip


def _default(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(f"cannot hash {type(value).__name__}")


def canonical_json(event: dict[str, Any]) -> bytes:
    body = {k: event.get(k) for k in HASHED_FIELDS}
    return json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=_default
    ).encode()


def link_hash(salt: bytes, prev_hash: bytes | None, event: dict[str, Any]) -> bytes:
    return hashlib.sha256(salt + (prev_hash or b"") + canonical_json(event)).digest()


def verify_chain(salt: bytes, events: list[dict[str, Any]]) -> tuple[bool, int | None]:
    """Events in seq order. Return (ok, first_bad_seq)."""
    prev: bytes | None = None
    expected_seq = 1
    for e in events:
        if e["seq"] != expected_seq or (e.get("prev_hash") or None) != prev:
            return False, e["seq"]
        if bytes(e["hash"]) != link_hash(salt, prev, e):
            return False, e["seq"]
        prev = bytes(e["hash"])
        expected_seq += 1
    return True, None
