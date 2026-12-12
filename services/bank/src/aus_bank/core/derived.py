"""Derived figures, computed by the server so the LLM never does arithmetic on money."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

PAISE = Decimal("0.01")


def fd_maturity_amount(
    principal: Decimal, rate_pct: Decimal, start: date, maturity: date
) -> Decimal:
    """Quarterly compounding over the deposit's term. Spoken with 'this is an estimate'."""
    years = Decimal((maturity - start).days) / Decimal(365)
    quarterly = Decimal(1) + Decimal(rate_pct) / Decimal(400)
    value = Decimal(principal) * quarterly ** (Decimal(4) * years)
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


def available_credit(limit: Decimal, outstanding: Decimal) -> Decimal:
    return max(Decimal(limit) - Decimal(outstanding), Decimal(0)).quantize(PAISE)


def days_between(start: date, end: date) -> int:
    return (end - start).days
