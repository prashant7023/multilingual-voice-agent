"""Derived figures, computed by the server so the LLM never does arithmetic on money. Phase 3."""

from datetime import date
from decimal import Decimal


def fd_maturity_amount(
    principal: Decimal, rate_pct: Decimal, start: date, maturity: date
) -> Decimal:
    """Quarterly compounding over the deposit's term. Spoken with 'this is an estimate'."""
    raise NotImplementedError("Phase 3")


def available_credit(limit: Decimal, outstanding: Decimal) -> Decimal:
    raise NotImplementedError("Phase 3")


def days_between(start: date, end: date) -> int:
    raise NotImplementedError("Phase 3")
