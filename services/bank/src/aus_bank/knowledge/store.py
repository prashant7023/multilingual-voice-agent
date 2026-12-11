"""Loads kb/built/ at startup and answers rate lookups and passage searches. Phase 3."""

from dataclasses import dataclass
from pathlib import Path

from aus_bank.config import REPO_ROOT

KB_BUILT = REPO_ROOT / "kb" / "built"


@dataclass
class RateRow:
    product: str
    variant: str
    tenure_min_days: int | None
    tenure_max_days: int | None
    amount_band: str | None
    rate_pct: str
    effective_date: str
    source_ref: str


@dataclass
class Passage:
    passage_id: str
    document: str
    section: str
    text: str
    summary_en: str


class KnowledgeStore:
    def __init__(self, built_dir: Path = KB_BUILT) -> None:
        self.built_dir = built_dir
        self.rates: list[RateRow] = []
        self.passages: list[Passage] = []

    def load(self) -> None:
        raise NotImplementedError("Phase 3")

    def lookup_rates(
        self,
        product: str,
        variant: str | None = None,
        tenure_days: int | None = None,
        amount: float | None = None,
    ) -> list[RateRow]:
        raise NotImplementedError("Phase 3")

    def search(self, query: str, k: int = 3) -> list[Passage]:
        raise NotImplementedError("Phase 3")
