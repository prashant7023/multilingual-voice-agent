"""Indian formats for money and dates, shared by the control layer, the agent and the evals."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

PAISE = Decimal("0.01")


def group_indian(whole: int) -> str:
    """1234567 -> '12,34,567' (lakh/crore grouping)."""
    s = str(abs(whole))
    if len(s) <= 3:
        out = s
    else:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        out = ",".join([*parts, tail])
    return f"-{out}" if whole < 0 else out


def format_inr(amount: Decimal | int | float, symbol: bool = True) -> str:
    """Decimal('205023.35') -> '₹2,05,023.35'; whole rupees drop the paise."""
    value = Decimal(str(amount)).quantize(PAISE, rounding=ROUND_HALF_UP)
    whole = int(value)
    paise = abs(value - whole)
    text = group_indian(whole)
    if paise:
        text += f".{int(paise * 100):02d}"
    return f"₹{text}" if symbol else text


def canonical_amount(amount: Decimal | int | float) -> str:
    """The plain form used in grounding facts: '205023.35', '500000'."""
    value = Decimal(str(amount)).quantize(PAISE, rounding=ROUND_HALF_UP)
    return str(int(value)) if value == int(value) else f"{value:.2f}"


def spoken_date(d: date) -> str:
    """date(2027, 5, 27) -> '27 May 2027'."""
    return f"{d.day} {d.strftime('%B')} {d.year}"


def masked(number: str) -> str:
    """'2201234567892752' -> 'XXXXXXXXXXXX2752'."""
    return "X" * max(len(number) - 4, 0) + number[-4:]


def spoken_last4(number: str) -> str:
    """'2201234567892752' -> '2 7 5 2', read digit by digit."""
    return " ".join(number[-4:])
