"""Reads the knowledge base's rates sheet.

Generated deposits use the same rates the agent quotes, so data and answers never disagree.
"""

import csv
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from aus_mockdata.spec import KB_SOURCE

RATES_CSV = KB_SOURCE / "rates_at_a_glance.csv"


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


def _int(v: str) -> int | None:
    return int(v) if v.strip() else None


def load_rates(path: Path = RATES_CSV) -> list[RateRow]:
    with path.open(encoding="utf-8", newline="") as f:
        return [
            RateRow(
                id=r["id"],
                category=r["category"],
                product=r["product"],
                variant=r["variant"],
                tenure_min_days=_int(r["tenure_min_days"]),
                tenure_max_days=_int(r["tenure_max_days"]),
                amount_min=_int(r["amount_min"]),
                amount_max=_int(r["amount_max"]),
                value_min=Decimal(r["value_min"]),
                value_max=Decimal(r["value_max"]),
                unit=r["unit"],
                effective_date=r["effective_date"],
                note=r["note"],
            )
            for r in csv.DictReader(f)
        ]


def fd_rate(rows: list[RateRow], tenure_days: int, senior: bool) -> Decimal:
    variant = "senior_citizen" if senior else "regular"
    for r in rows:
        if (
            r.product == "Fixed deposit"
            and r.variant == variant
            and r.tenure_min_days is not None
            and r.tenure_max_days is not None
            and r.tenure_min_days <= tenure_days <= r.tenure_max_days
        ):
            return r.value_min
    raise LookupError(f"no fixed deposit rate for {tenure_days} days ({variant})")
