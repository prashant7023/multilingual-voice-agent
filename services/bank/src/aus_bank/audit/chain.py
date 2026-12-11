"""SHA-256 hash chain over canonical JSON events. Phase 3.

hash_n = SHA-256(salt || prev_hash || canonical_json(event_n))
Any edit, insertion or deletion breaks every later hash, which `verify_chain` detects.
"""

from typing import Any


def canonical_json(event: dict[str, Any]) -> bytes:
    raise NotImplementedError("Phase 3")


def link_hash(salt: bytes, prev_hash: bytes | None, event: dict[str, Any]) -> bytes:
    raise NotImplementedError("Phase 3")


def verify_chain(salt: bytes, events: list[dict[str, Any]]) -> tuple[bool, int | None]:
    """Return (ok, first_bad_seq)."""
    raise NotImplementedError("Phase 3")
