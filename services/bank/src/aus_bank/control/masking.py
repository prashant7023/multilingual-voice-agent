"""Masking: no full identifier and no verification answer leaves the control layer or reaches
the audit log."""

import re
from typing import Any

from aus_shared.formatting import masked, spoken_last4

# Arguments that may carry a verification answer or a one-time code: never logged.
SECRET_ARGS = frozenset({"value", "digits", "code", "otp", "pin", "cvv", "password"})
_LONG_DIGITS = re.compile(r"\d{5,}")

__all__ = ["mask_args", "mask_text", "masked", "spoken_last4"]


def mask_text(text: str) -> str:
    """Keep at most the last 4 digits of any run of 5 or more: '4821' stays, a full number
    becomes 'XXXXXXXXXXXX2752'."""
    return _LONG_DIGITS.sub(lambda m: masked(m.group()), text)


def mask_args(args: dict[str, Any]) -> dict[str, Any]:
    """Tool arguments as they may appear in the audit log."""
    out: dict[str, Any] = {}
    for key, value in args.items():
        if key.lower() in SECRET_ARGS:
            out[key] = "[redacted]"
        elif isinstance(value, str):
            out[key] = mask_text(value)
        else:
            out[key] = value
    return out
