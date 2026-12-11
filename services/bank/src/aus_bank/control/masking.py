"""Masking: no full identifier leaves the control layer. Implemented in Phase 3."""

from typing import Any


def mask_last4(value: str) -> str:
    """'0123456789' -> 'XXXXXX6789'."""
    raise NotImplementedError("Phase 3")


def spoken_last4(last4: str) -> str:
    """'4821' -> 'ending 4 8 2 1' for the voice."""
    raise NotImplementedError("Phase 3")


def mask_args(args: dict[str, Any]) -> dict[str, Any]:
    """Mask anything digit-like in tool arguments before they are written to the audit log.

    Phase 1 placeholder: replaces every digit, which is safe but loses detail.
    """
    return {
        k: ("".join("X" if c.isdigit() else c for c in v) if isinstance(v, str) else v)
        for k, v in args.items()
    }
