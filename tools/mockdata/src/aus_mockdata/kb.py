"""Builds kb/built/ from kb/source/: validated rates, a readable rates document, passages,
products and glossary. Run with `uv run aus-mockdata kb`.

The rates CSV is the single source for every rate and charge. The narrative documents point
to it instead of repeating figures, so a figure can never disagree with itself.
"""

import csv
import itertools
import json
import re
import shutil
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from aus_mockdata.rates import RateRow, load_rates
from aus_mockdata.spec import KB_BUILT, KB_SOURCE

NARRATIVE_DOCS = ("casa_td", "assets", "mf_insurance_3in1")
RATES_DOC = "rates_at_a_glance"
SIMULATED_BANNER = (
    "> **SIMULATED — illustrative content, not AU Small Finance Bank's published terms or "
    "rates.** Written for the AUreka hackathon prototype."
)
CATEGORY_TITLES = {
    "savings_interest": "Savings account interest",
    "fd_interest": "Fixed deposit interest",
    "rd_interest": "Recurring deposit interest",
    "loan_interest": "Loan interest",
    "card_fee": "Card fees and charges",
    "service_charge": "Service charges",
}


class KbError(ValueError):
    pass


@dataclass
class Passage:
    passage_id: str
    document: str
    section: str
    text: str
    summary_en: str


@dataclass
class KbReport:
    rates: int
    passages: int
    products: int
    glossary: int
    tokens_estimate: int

    def summary(self) -> str:
        return (
            f"Built kb/built: {self.rates} rate rows, {self.passages} passages, "
            f"{self.products} products, {self.glossary} glossary terms; "
            f"about {self.tokens_estimate:,} tokens of approved content"
        )


# ---------------------------------------------------------------------------
# Rates
# ---------------------------------------------------------------------------


def validate_rates(rows: list[RateRow]) -> None:
    ids = [r.id for r in rows]
    if len(ids) != len(set(ids)):
        raise KbError("duplicate rate ids")
    groups: dict[tuple[str, str], list[RateRow]] = defaultdict(list)
    for r in rows:
        if r.category not in CATEGORY_TITLES:
            raise KbError(f"{r.id}: unknown category {r.category}")
        if r.value_min > r.value_max:
            raise KbError(f"{r.id}: value_min above value_max")
        if (r.tenure_min_days is None) != (r.tenure_max_days is None):
            raise KbError(f"{r.id}: tenure needs both ends")
        if r.tenure_min_days is not None:
            if r.tenure_min_days > r.tenure_max_days:
                raise KbError(f"{r.id}: tenure range reversed")
            groups[(r.product, r.variant)].append(r)
    # A tenure may match exactly one row per product and variant, or get_rate is ambiguous.
    for (product, variant), rs in groups.items():
        rs = sorted(rs, key=lambda r: r.tenure_min_days)
        for a, b in itertools.pairwise(rs):
            if b.tenure_min_days <= a.tenure_max_days:
                raise KbError(f"{product} ({variant}): {a.id} and {b.id} overlap")


def _days(d: int) -> str:
    if d % 365 == 0:
        years = d // 365
        return f"{years} year" + ("s" if years > 1 else "")
    return f"{d} days"


def _amount(v: int | None) -> str:
    return "" if v is None else f"{v:,}"


def _value(r: RateRow) -> str:
    v = f"{r.value_min}" if r.value_min == r.value_max else f"{r.value_min} to {r.value_max}"
    return f"{v} {r.unit}"


def render_rates(rows: list[RateRow]) -> str:
    effective = rows[0].effective_date
    out = [
        "# Rates at a Glance",
        "",
        SIMULATED_BANNER,
        "",
        f"Effective {effective}. Every figure the phone agent quotes comes from this sheet.",
    ]
    for category, title in CATEGORY_TITLES.items():
        rs = [r for r in rows if r.category == category]
        if not rs:
            continue
        out += ["", f"## {title}", ""]
        if category == "savings_interest":
            out += ["| Balance slab | Rate | Note |", "| --- | --- | --- |"]
            for r in rs:
                hi = f"{_amount(r.amount_max)}" if r.amount_max else "and above"
                out.append(f"| {_amount(r.amount_min)} to {hi} | {_value(r)} | {r.note} |")
        elif category in ("fd_interest", "rd_interest"):
            out += [
                "| Product | Variant | Tenure | Rate | Note |",
                "| --- | --- | --- | --- | --- |",
            ]
            for r in rs:
                tenure = (
                    _days(r.tenure_min_days)
                    if r.tenure_min_days == r.tenure_max_days
                    else f"{_days(r.tenure_min_days)} to {_days(r.tenure_max_days)}"
                )
                variant = r.variant.replace("_", " ")
                out.append(f"| {r.product} | {variant} | {tenure} | {_value(r)} | {r.note} |")
        else:
            out += ["| Item | Applies to | Charge or rate | Note |", "| --- | --- | --- | --- |"]
            for r in rs:
                out.append(f"| {r.product} | {r.variant} | {_value(r)} | {r.note} |")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Passages
# ---------------------------------------------------------------------------


def slugify(heading: str) -> str:
    s = re.sub(r"[^a-z0-9\s-]", "", heading.lower())
    return re.sub(r"[\s-]+", "-", s).strip("-")


def _summary(section: str, body: str) -> str:
    """First sentence of prose; else the first list item; else the heading itself."""
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    for line in lines:
        if not line.startswith(("|", "-", ">", "#")):
            return re.split(r"(?<=[.!?])\s", line, maxsplit=1)[0]
    for line in lines:
        if line.startswith("- "):
            return f"{section}: {line[2:].replace('**', '')}"
    return section


def split_passages(doc: str, markdown: str) -> list[Passage]:
    """One passage per '## ' section. The title and banner are not passages."""
    passages, current, lines = [], None, []
    for line in markdown.splitlines():
        if line.startswith("## "):
            if current:
                passages.append((current, "\n".join(lines).strip()))
            current, lines = line[3:].strip(), []
        elif current is not None:
            lines.append(line)
    if current:
        passages.append((current, "\n".join(lines).strip()))
    out = []
    for section, body in passages:
        if not body:
            raise KbError(f"{doc}: section '{section}' is empty")
        out.append(
            Passage(
                passage_id=f"{doc}#{slugify(section)}",
                document=doc,
                section=section,
                text=f"{section}\n\n{body}",
                summary_en=_summary(section, body),
            )
        )
    ids = [p.passage_id for p in out]
    if len(ids) != len(set(ids)):
        raise KbError(f"{doc}: duplicate section headings")
    return out


def estimate_tokens(text: str) -> int:
    """Rough: about 4 characters per token for English prose."""
    return len(text) // 4


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def build(source: Path = KB_SOURCE, built: Path = KB_BUILT) -> KbReport:
    built.mkdir(parents=True, exist_ok=True)

    rates = load_rates(source / f"{RATES_DOC}.csv")
    validate_rates(rates)
    shutil.copyfile(source / f"{RATES_DOC}.csv", built / "rates.csv")
    rates_md = render_rates(rates)
    (built / f"{RATES_DOC}.md").write_text(rates_md, encoding="utf-8")

    passages: list[Passage] = []
    all_text = rates_md
    for doc in NARRATIVE_DOCS:
        md = (source / f"{doc}.md").read_text(encoding="utf-8")
        if "SIMULATED" not in md.split("\n## ", 1)[0]:
            raise KbError(f"{doc}.md must carry the SIMULATED banner before its first section")
        passages += split_passages(doc, md)
        all_text += md
    passages += split_passages(RATES_DOC, rates_md)

    with (built / "passages.jsonl").open("w", encoding="utf-8") as f:
        for p in passages:
            f.write(json.dumps(p.__dict__, ensure_ascii=False) + "\n")

    passage_ids = {p.passage_id for p in passages}
    with (source / "products.csv").open(encoding="utf-8", newline="") as f:
        products = list(csv.DictReader(f))
    for p in products:
        if p["source"] not in passage_ids:
            raise KbError(f"product '{p['product']}' cites missing passage {p['source']}")
    shutil.copyfile(source / "products.csv", built / "products.csv")

    with (source / "glossary.csv").open(encoding="utf-8", newline="") as f:
        glossary = list(csv.DictReader(f))
    shutil.copyfile(source / "glossary.csv", built / "glossary.csv")

    return KbReport(
        rates=len(rates),
        passages=len(passages),
        products=len(products),
        glossary=len(glossary),
        tokens_estimate=estimate_tokens(all_text),
    )
