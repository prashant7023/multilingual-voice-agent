"""Turn what the caller said ("Royale wala", "ending 4821", "credit card") into one of their
own products, or a list of options to ask about. Never guesses between several."""

import re
from dataclasses import dataclass, field
from typing import Any

KIND_WORDS = {
    "debit": ("debit", "डेबिट", "atm card"),
    "credit": ("credit", "क्रेडिट"),
    "savings": ("savings", "saving", "bachat", "बचत", "khata", "खाता", "account"),
    "fd": ("fd", "fixed", "deposit", "एफडी", "सावधि", "jama"),
    "loan": ("loan", "emi", "लोन", "कर्ज", "karz", "ऋण"),
}


@dataclass
class Candidate:
    kind: str  # savings | debit | credit | fd | loan
    key: str  # account number or card id; never leaves the control layer
    last4: str
    label: str  # account or card type, e.g. 'Royale', 'RuPay Platinum'
    row: dict[str, Any] = field(default_factory=dict)

    def option(self) -> str:
        noun = {"savings": f"{self.label} savings account", "debit": f"Debit card ({self.label})",
                "credit": f"Credit card ({self.label})", "fd": "Fixed deposit",
                "loan": self.label}[self.kind]  # fmt: skip
        return f"{noun} ending {' '.join(self.last4)}"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def resolve(candidates: list[Candidate], hint: str | None) -> list[Candidate]:
    """Return the matching candidates.

    - no hint: everything (one -> use it; several -> ask)
    - digits: match the last 4; a 4-digit hint that matches nothing returns []
    - words: match a product type ('royale', 'ixigo') or a kind ('credit', 'debit')
    - a hint that matches nothing in words is treated as no hint
    """
    if not hint or not candidates:
        return candidates
    h = _norm(hint)
    digits = "".join(re.findall(r"\d", h))
    if len(digits) >= 4:
        return [c for c in candidates if c.last4 == digits[-4:]]

    by_label = [c for c in candidates if c.label.lower() in h or _label_word_in(c.label, h)]
    if by_label:
        return by_label
    kinds = {k for k, words in KIND_WORDS.items() if any(w in h for w in words)}
    by_kind = [c for c in candidates if c.kind in kinds]
    return by_kind or candidates


def _label_word_in(label: str, hint: str) -> bool:
    """'Royale Debit Card' matches a hint containing 'royale'; generic words do not count."""
    generic = {"card", "debit", "credit", "loan", "classic", "platinum", "gold", "plus"}
    words = [w for w in re.findall(r"[a-z0-9+]+", label.lower()) if w not in generic]
    return any(re.search(rf"\b{re.escape(w)}\b", hint) for w in words)
