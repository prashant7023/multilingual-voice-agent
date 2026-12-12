"""Knowledge tools: figures from the rates table, facts from approved passages."""

import re
from typing import Any

from aus_bank.control.context import ToolContext
from aus_bank.control.registry import tool
from aus_bank.knowledge.store import (
    RateRow,
    parse_amount,
    parse_tenure_days,
    tenure_label,
)
from aus_shared.envelope import ReasonCode, ResultStatus, ToolResult
from aus_shared.tools import ToolName

PROFILE_CAVEAT = "Final rate and terms depend on the customer's profile."
SENIOR = re.compile(r"senior|वरिष्ठ|varishth|60\+|buzurg|बुज़ुर्ग", re.I)


def _item(r: RateRow) -> dict[str, Any]:
    value = str(r.value_min) if r.value_min == r.value_max else f"{r.value_min} to {r.value_max}"
    return {
        "id": r.id,
        "product": r.product,
        "variant": r.variant.replace("_", " "),
        "tenure": tenure_label(r) or None,
        "value": value,
        "unit": r.unit,
        "note": r.note or None,
        "effective_date": r.effective_date,
    }


def _facts(rows: list[RateRow]) -> list[str]:
    out: set[str] = set()
    for r in rows:
        out |= {str(r.value_min), str(r.value_max), r.effective_date}
        out |= {
            str(v)
            for v in (r.tenure_min_days, r.tenure_max_days, r.amount_min, r.amount_max)
            if v is not None
        }
    return sorted(out)


def _answer(rows: list[RateRow]) -> ToolResult:
    return ToolResult.ok(
        {"rates": [_item(r) for r in rows], "caveat": PROFILE_CAVEAT}, facts=_facts(rows)
    )


@tool(ToolName.GET_RATE)
async def get_rate(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: product, variant?, tenure?, amount?. Exact rows from the rates table, or
    needs_clarification when the question matches several rows."""
    store = ctx.knowledge
    # The product words decide the product; the variant ("Visa Gold") only narrows it, so a
    # variant word can never pull in another product ("gold" -> gold loan).
    asked = " ".join(str(args.get(k) or "") for k in ("product", "variant"))
    product = store.match_product(str(args.get("product") or "")) or store.match_product(asked)
    if product is None:
        return ToolResult.refused(ResultStatus.NOT_FOUND, ReasonCode.NO_APPROVED_CONTENT)
    rows = store.rows_for(product)

    # Variant: senior citizen, or a named card or account type.
    variant_text = str(args.get("variant") or "") + " " + asked
    variants = {r.variant for r in rows}
    if SENIOR.search(variant_text) and "senior_citizen" in variants:
        rows = [r for r in rows if r.variant == "senior_citizen"]
    else:
        named = [
            v
            for v in variants
            if v.lower()
            not in ("all", "regular", "individuals", "fixed", "floating", "senior_citizen")
            and v.lower() in variant_text.lower()
        ]
        if named:
            rows = [r for r in rows if r.variant in named]
        elif len(variants) > 2 and not ({"regular", "senior_citizen"} >= variants):
            return ToolResult(
                status=ResultStatus.NEEDS_CLARIFICATION,
                reason=ReasonCode.AMBIGUOUS,
                options=sorted(v for v in variants),
                data={"product": product, "question": "which type"},
            )

    # Tenure: deposits are priced by tenure; ask rather than list every band.
    ranges = {(r.tenure_min_days, r.tenure_max_days) for r in rows if r.tenure_min_days}
    if len(ranges) > 1:
        days = parse_tenure_days(str(args.get("tenure") or ""))
        if days is None:
            regular = [r for r in rows if r.variant != "senior_citizen"] or rows
            return ToolResult(
                status=ResultStatus.NEEDS_CLARIFICATION,
                reason=ReasonCode.AMBIGUOUS,
                options=[tenure_label(r) for r in regular],
                data={"product": product, "question": "which tenure"},
            )
        rows = [r for r in rows if r.tenure_min_days <= days <= r.tenure_max_days]
        if not rows:
            return ToolResult.refused(
                ResultStatus.NOT_FOUND,
                ReasonCode.NO_APPROVED_CONTENT,
                data={"product": product, "tenure_days": days, "offered": "see options"},
            )

    # Amount: savings slabs and deposit bands.
    amount = parse_amount(str(args.get("amount") or ""))
    if amount is not None and any(r.amount_min is not None for r in rows):
        in_band = [
            r
            for r in rows
            if (r.amount_min or 0) <= amount and (r.amount_max is None or amount <= r.amount_max)
        ]
        rows = in_band or rows
    return _answer(rows)


@tool(ToolName.SEARCH_KNOWLEDGE)
async def search_knowledge(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: query (English, written by the LLM). Approved passages with their IDs."""
    passages = ctx.knowledge.search(str(args.get("query") or ""), k=3)
    if not passages:
        return ToolResult.refused(ResultStatus.NOT_FOUND, ReasonCode.NO_APPROVED_CONTENT)
    facts = sorted({n for p in passages for n in re.findall(r"\d[\d,.]*", p.text)})
    return ToolResult.ok(
        {
            "passages": [
                {"id": p.passage_id, "section": p.section, "text": p.text} for p in passages
            ]
        },
        facts=facts,
    )
