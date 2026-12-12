"""Approved content, loaded from kb/built/ at startup.

- `lookup_rates` answers figure questions from the rates table (the only source of figures)
- `search` is a small keyword search over passages; the whole knowledge base also sits in the
  agent's cached prompt (decision 46), so this tool is a fallback and an audit aid
"""

import csv
import json
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from aus_bank.config import REPO_ROOT

KB_BUILT = REPO_ROOT / "kb" / "built"

# Caller words -> rates-table product. The longest matching phrase wins, so
# "tax saver fd" is not read as "fd".
PRODUCT_ALIASES: dict[str, tuple[str, ...]] = {
    "Fixed deposit": ("fixed deposit", "fd", "term deposit", "सावधि जमा", "एफडी", "sawadhi"),
    "Tax saver fixed deposit": ("tax saver", "tax saving fd", "tax saving deposit", "80c fd"),
    "Recurring deposit": ("recurring deposit", "rd", "आवर्ती"),
    "Savings account": ("savings account", "savings", "saving account", "bachat", "बचत खाता"),
    "Home loan": ("home loan", "housing loan", "ghar", "होम लोन"),
    "Loan against property": ("loan against property", "property loan", "lap"),
    "Car loan": ("car loan", "car"),
    "Two-wheeler loan": ("two-wheeler", "two wheeler", "bike loan", "scooter"),
    "Personal loan": ("personal loan", "personal"),
    "Gold loan": ("gold loan", "sona", "gold jewellery loan"),
    "Business loan": ("business loan", "business", "msme"),
    "Debit card annual fee": ("debit card annual fee", "debit card fee", "debit card charge",
                              "debit card"),
    "Debit card replacement": ("card replacement", "replacement card", "new card fee"),
    "Credit card annual fee": ("credit card annual fee", "credit card fee", "annual fee",
                               "credit card"),
    "Credit card finance charge": ("finance charge", "credit card interest"),
    "Credit card late payment fee": ("late payment", "late fee"),
    "Non-maintenance of minimum balance": ("minimum balance", "min balance", "amb",
                                           "non-maintenance"),
    "Cheque book": ("cheque book", "cheque", "check book"),
    "Duplicate statement": ("duplicate statement", "statement"),
    "SMS alerts": ("sms alert", "sms"),
    "NEFT and RTGS (online)": ("neft", "rtgs"),
    "Cash deposit at branch": ("cash deposit",),
    "Loan EMI bounce": ("emi bounce", "bounce"),
    "Home loan prepayment (floating rate)": ("prepayment", "prepay", "part payment"),
    "Personal loan foreclosure": ("foreclosure", "foreclose", "close loan early"),
}  # fmt: skip

STOPWORDS = {"the", "a", "an", "is", "are", "of", "for", "to", "in", "on", "and", "or",
             "what", "how", "do", "does", "i", "my", "me", "can", "with", "kya", "hai",
             "ka", "ki", "ke", "mein", "par"}  # fmt: skip


@dataclass(frozen=True)
class RateRow:
    id: str
    category: str
    product: str
    variant: str
    tenure_min_days: int | None
    tenure_max_days: int | None
    amount_min: int | None
    amount_max: int | None
    value_min: Decimal
    value_max: Decimal
    unit: str
    effective_date: str
    note: str


@dataclass(frozen=True)
class Passage:
    passage_id: str
    document: str
    section: str
    text: str
    summary_en: str


def _int(v: str) -> int | None:
    return int(v) if v.strip() else None


def parse_tenure_days(text: str) -> int | None:
    """'1 year' -> 365, '18 months' -> 547, '444 days', '2 saal' -> 730."""
    m = re.search(
        r"(\d+(?:\.\d+)?)\s*(day|din|दिन|month|mahine|mahina|महीन|year|yr|saal|sal|साल|varsh|वर्ष)",
        text.lower(),
    )
    if not m:
        return None
    n, unit = float(m.group(1)), m.group(2)
    if unit in ("day", "din", "दिन"):
        return round(n)
    if unit in ("month", "mahine", "mahina", "महीन"):
        return round(n * 365 / 12)
    return round(n * 365)


def parse_amount(text: str) -> int | None:
    """'500000', '5 lakh', '2 crore', '50 hazaar', '₹1,50,000' -> rupees."""
    t = text.lower().replace(",", "").replace("₹", "")
    m = re.search(
        r"(\d+(?:\.\d+)?)\s*(lakh|lac|लाख|crore|cr|करोड़|hazaar|hazar|thousand|k\b|हज़ार)?", t
    )
    if not m:
        return None
    n = float(m.group(1))
    mult = {"lakh": 1e5, "lac": 1e5, "लाख": 1e5, "crore": 1e7, "cr": 1e7, "करोड़": 1e7,
            "hazaar": 1e3, "hazar": 1e3, "thousand": 1e3, "k": 1e3, "हज़ार": 1e3}  # fmt: skip
    return round(n * mult.get(m.group(2) or "", 1))


def tenure_label(r: RateRow) -> str:
    def one(d: int) -> str:
        return f"{d // 365} year{'s' if d >= 730 else ''}" if d % 365 == 0 else f"{d} days"

    if r.tenure_min_days is None:
        return ""
    if r.tenure_min_days == r.tenure_max_days:
        return one(r.tenure_min_days)
    return f"{one(r.tenure_min_days)} to {one(r.tenure_max_days)}"


class KnowledgeStore:
    def __init__(self, built_dir: Path = KB_BUILT) -> None:
        self.built_dir = built_dir
        self.rates: list[RateRow] = []
        self.passages: list[Passage] = []
        self.glossary: dict[str, str] = {}

    def load(self) -> "KnowledgeStore":
        with (self.built_dir / "rates.csv").open(encoding="utf-8", newline="") as f:
            self.rates = [
                RateRow(r["id"], r["category"], r["product"], r["variant"],
                        _int(r["tenure_min_days"]), _int(r["tenure_max_days"]),
                        _int(r["amount_min"]), _int(r["amount_max"]), Decimal(r["value_min"]),
                        Decimal(r["value_max"]), r["unit"], r["effective_date"], r["note"])
                for r in csv.DictReader(f)
            ]  # fmt: skip
        with (self.built_dir / "passages.jsonl").open(encoding="utf-8") as f:
            self.passages = [Passage(**json.loads(line)) for line in f if line.strip()]
        with (self.built_dir / "glossary.csv").open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                self.glossary[r["hindi"].lower()] = r["english"].lower()
                self.glossary[r["roman"].lower()] = r["english"].lower()
        return self

    # --- rates -----------------------------------------------------------------
    def match_product(self, text: str) -> str | None:
        t = f" {text.lower()} "
        best, best_len = None, 0
        for product, aliases in PRODUCT_ALIASES.items():
            for alias in (product.lower(), *aliases):
                pattern = rf"(?<![\w]){re.escape(alias)}(?![\w])"
                if len(alias) > best_len and re.search(pattern, t):
                    best, best_len = product, len(alias)
        return best

    def rows_for(self, product: str) -> list[RateRow]:
        return [r for r in self.rates if r.product == product]

    # --- passages --------------------------------------------------------------
    def _terms(self, text: str) -> set[str]:
        words = re.findall(r"[\wऀ-ॿ]+", text.lower())
        terms = {w for w in words if w not in STOPWORDS and len(w) > 1}
        return terms | {self.glossary[w] for w in words if w in self.glossary}

    def search(self, query: str, k: int = 3) -> list[Passage]:
        q = self._terms(query)
        if not q:
            return []
        scored = []
        for p in self.passages:
            section_terms = self._terms(p.section)
            body_terms = self._terms(p.text)
            score = 2 * len(q & section_terms) + len(q & body_terms)
            if score:
                scored.append((score, p))
        scored.sort(key=lambda sp: -sp[0])
        return [p for _, p in scored[:k]]
