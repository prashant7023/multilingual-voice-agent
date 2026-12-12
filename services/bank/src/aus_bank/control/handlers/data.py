"""Personal data tools. Own data only, narrow fields, masked identifiers.

Each tool:
- reads the customer from the session (never from arguments);
- returns `needs_clarification` with options when several products match and the caller
  gave no usable hint;
- returns `facts`: the exact figures the agent may speak this turn (pre-speech grounding);
- computes any derived figure here, so the LLM does no arithmetic on money.
"""

import re
from datetime import date
from typing import Any

from aus_bank.control.context import ToolContext
from aus_bank.control.masking import mask_text
from aus_bank.control.registry import tool
from aus_bank.control.resolve import Candidate, resolve
from aus_bank.core import derived
from aus_bank.core import repository as repo
from aus_shared.envelope import ReasonCode, ResultStatus, ToolResult
from aus_shared.formatting import canonical_amount, format_inr, spoken_date, spoken_last4
from aus_shared.tools import ToolName

TOTAL_WORDS = re.compile(r"\b(total|all|sab|sabhi|saare|sare|combined)\b|सब|कुल")


def _cif(ctx: ToolContext) -> str:
    if not ctx.session.cif_id:  # policy guarantees L2+, which needs a customer
        raise PermissionError("no customer bound to this session")
    return ctx.session.cif_id


def money(value) -> dict[str, str]:
    return {"value": canonical_amount(value), "display": format_inr(value)}


def when(d: date) -> dict[str, str]:
    return {"value": d.isoformat(), "display": spoken_date(d)}


def clarify(matches: list[Candidate]) -> ToolResult:
    return ToolResult(
        status=ResultStatus.NEEDS_CLARIFICATION,
        reason=ReasonCode.AMBIGUOUS,
        options=[c.option() for c in matches],
        facts=[c.last4 for c in matches],
    )


def not_found(what: str) -> ToolResult:
    return ToolResult(status=ResultStatus.NOT_FOUND, data={"product": what, "held": False})


@tool(ToolName.GET_ACCOUNT_BALANCE)
async def get_account_balance(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: account_hint (optional): 'Royale wala', 'ending 4821', or 'total'."""
    cif = _cif(ctx)
    async with ctx.db.acquire() as conn:
        accounts = await repo.list_accounts(conn, cif)
    if not accounts:
        return not_found("savings account")
    hint = args.get("account_hint") or ""
    if TOTAL_WORDS.search(hint.lower()) and len(accounts) > 1:
        total = sum(a["balance"] for a in accounts)
        items = [
            {
                "account": f"{a['account_type']} savings ending {spoken_last4(a['account_no'])}",
                "balance": money(a["balance"]),
            }
            for a in accounts
        ]
        return ToolResult.ok(
            {"accounts": items, "total": money(total)},
            facts=[canonical_amount(a["balance"]) for a in accounts]
            + [canonical_amount(total)]
            + [a["account_no"][-4:] for a in accounts],
        )
    candidates = [
        Candidate("savings", a["account_no"], a["account_no"][-4:], a["account_type"], a)
        for a in accounts
    ]
    matches = resolve(candidates, hint)
    if not matches:
        return not_found("savings account matching that description")
    if len(matches) > 1:
        return clarify(matches)
    a = matches[0].row
    ending = spoken_last4(a["account_no"])
    return ToolResult.ok(
        {
            "account": f"{a['account_type']} savings account ending {ending}",
            "balance": money(a["balance"]),
        },
        facts=[canonical_amount(a["balance"]), a["account_no"][-4:]],
    )


@tool(ToolName.GET_FIXED_DEPOSIT)
async def get_fixed_deposit(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Principal, rate, maturity date, days left, estimated maturity amount."""
    cif = _cif(ctx)
    async with ctx.db.acquire() as conn:
        fds = await repo.get_fixed_deposits(conn, cif)
    if not fds:
        return not_found("fixed deposit")
    today = date.today()
    items, facts = [], []
    for fd in fds:
        maturity_amount = derived.fd_maturity_amount(
            fd["principal"], fd["rate_pct"], fd["start_date"], fd["maturity_date"]
        )
        days_left = max(derived.days_between(today, fd["maturity_date"]), 0)
        items.append(
            {
                "deposit": f"Fixed deposit ending {spoken_last4(fd['fd_id'])}",
                "principal": money(fd["principal"]),
                "rate_pct": str(fd["rate_pct"]),
                "booked_on": when(fd["start_date"]),
                "matures_on": when(fd["maturity_date"]),
                "days_to_maturity": days_left,
                "maturity_amount_estimate": money(maturity_amount),
                "estimate_note": "Estimate with quarterly compounding; final amount may differ.",
            }
        )
        facts += [
            canonical_amount(fd["principal"]),
            str(fd["rate_pct"]),
            fd["maturity_date"].isoformat(),
            canonical_amount(maturity_amount),
            str(days_left),
            fd["fd_id"][-4:],
        ]
    return ToolResult.ok({"fixed_deposits": items}, facts=facts)


@tool(ToolName.GET_LOAN_DETAILS)
async def get_loan_details(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Outstanding, EMI, EMIs paid and left, next due date."""
    cif = _cif(ctx)
    async with ctx.db.acquire() as conn:
        loans = await repo.get_loans(conn, cif)
    if not loans:
        return not_found("loan")
    items, facts = [], []
    for ln in loans:
        items.append(
            {
                "loan": f"{ln['loan_type']} ending {spoken_last4(ln['loan_id'])}",
                "outstanding": money(ln["outstanding"]),
                "emi": money(ln["emi"]),
                "emis_paid": ln["emis_paid"],
                "emis_left": ln["emis_left"],
                "next_due": when(ln["next_due_date"]),
            }
        )
        facts += [
            canonical_amount(ln["outstanding"]),
            canonical_amount(ln["emi"]),
            str(ln["emis_paid"]),
            str(ln["emis_left"]),
            ln["next_due_date"].isoformat(),
            ln["loan_id"][-4:],
        ]
    return ToolResult.ok({"loans": items}, facts=facts)


@tool(ToolName.GET_CREDIT_CARD)
async def get_credit_card(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Type, last 4, outstanding, limit, available limit, due and bill dates."""
    cif = _cif(ctx)
    async with ctx.db.acquire() as conn:
        cards = await repo.list_credit_cards(conn, cif)
    if not cards:
        return not_found("credit card")
    items, facts = [], []
    for c in cards:
        available = derived.available_credit(c["credit_limit"], c["outstanding"])
        items.append(
            {
                "card": f"{c['card_type']} credit card ending {spoken_last4(c['last4'])}",
                "status": c["status"],
                "outstanding": money(c["outstanding"]),
                "credit_limit": money(c["credit_limit"]),
                "available_limit": money(available),
                "statement_date": when(c["bill_date"]),
                "payment_due": when(c["due_date"]),
            }
        )
        facts += [
            canonical_amount(c["outstanding"]),
            canonical_amount(c["credit_limit"]),
            canonical_amount(available),
            c["due_date"].isoformat(),
            c["bill_date"].isoformat(),
            c["last4"],
        ]
    return ToolResult.ok({"credit_cards": items}, facts=facts)


@tool(ToolName.GET_DEBIT_CARD_STATUS)
async def get_debit_card_status(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: card_hint (optional). Type, last 4, block status, the three channel switches."""
    cif = _cif(ctx)
    async with ctx.db.acquire() as conn:
        cards = await repo.list_debit_cards(conn, cif)
    if not cards:
        return not_found("debit card")
    candidates = [Candidate("debit", c["card_id"], c["last4"], c["card_type"], c) for c in cards]
    matches = resolve(candidates, args.get("card_hint"))
    if not matches:
        return not_found("debit card matching that description")
    if len(matches) > 1:
        return clarify(matches)
    c = matches[0].row
    onoff = {True: "on", False: "off"}
    return ToolResult.ok(
        {
            "card": f"{c['card_type']} debit card ending {spoken_last4(c['last4'])}",
            "linked_account": f"{c['account_type']} savings ending {spoken_last4(c['account_no'])}",
            "status": c["status"],
            "online_payments": onoff[c["ecom_on"]],
            "shop_payments": onoff[c["pos_on"]],
            "atm_withdrawals": onoff[c["atm_on"]],
        },
        facts=[c["last4"], c["account_no"][-4:]],
    )


@tool(ToolName.GET_RECENT_TRANSACTIONS)
async def get_recent_transactions(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """args: account_hint (optional), count (1-5). Savings accounts unless the hint names an
    FD, loan or credit card."""
    cif = _cif(ctx)
    limit = max(1, min(int(args.get("count") or 5), ctx.policy.limits.max_transactions))
    async with ctx.db.acquire() as conn:
        accounts = await repo.list_accounts(conn, cif)
        fds = await repo.get_fixed_deposits(conn, cif)
        loans = await repo.get_loans(conn, cif)
        cards = await repo.list_credit_cards(conn, cif)
        candidates = (
            [
                Candidate("savings", a["account_no"], a["account_no"][-4:], a["account_type"], a)
                for a in accounts
            ]
            + [Candidate("fd", f["fd_id"], f["fd_id"][-4:], "Fixed deposit", f) for f in fds]
            + [
                Candidate("loan", ln["loan_id"], ln["loan_id"][-4:], ln["loan_type"], ln)
                for ln in loans
            ]
            + [
                Candidate("credit", c["card_account_no"], c["last4"], c["card_type"], c)
                for c in cards
            ]
        )
        hint = args.get("account_hint")
        matches = (
            resolve(candidates, hint) if hint else [c for c in candidates if c.kind == "savings"]
        )
        if not matches:
            return not_found("account matching that description")
        if len(matches) > 1:
            return clarify(matches)
        chosen = matches[0]
        txns = await repo.recent_transactions(conn, cif, chosen.key, limit)
    items = [
        {
            "date": when(t["txn_date"]),
            "description": mask_text(t["description"]),
            "type": "credit" if t["cr_dr"] == "CR" else "debit",
            "amount": money(t["amount"]),
        }
        for t in txns
    ]
    facts = [canonical_amount(t["amount"]) for t in txns] + [
        t["txn_date"].isoformat() for t in txns
    ]
    return ToolResult.ok(
        {"account": chosen.option(), "transactions": items}, facts=[*facts, chosen.last4]
    )


@tool(ToolName.GET_RELATIONSHIP_SUMMARY)
async def get_relationship_summary(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    """Products held, one headline figure each."""
    cif = _cif(ctx)
    async with ctx.db.acquire() as conn:
        accounts = await repo.list_accounts(conn, cif)
        fds = await repo.get_fixed_deposits(conn, cif)
        loans = await repo.get_loans(conn, cif)
        dcards = await repo.list_debit_cards(conn, cif)
        ccards = await repo.list_credit_cards(conn, cif)
    savings_total = sum((a["balance"] for a in accounts), start=0)
    fd_total = sum((f["principal"] for f in fds), start=0)
    loan_total = sum((ln["outstanding"] for ln in loans), start=0)
    cc_total = sum((c["outstanding"] for c in ccards), start=0)
    data = {
        "savings_accounts": {"count": len(accounts), "total_balance": money(savings_total)},
        "fixed_deposits": {"count": len(fds), "total_principal": money(fd_total)},
        "loans": {"count": len(loans), "total_outstanding": money(loan_total)},
        "debit_cards": {
            "count": len(dcards),
            "statuses": sorted({c["status"] for c in dcards}),
        },
        "credit_cards": {"count": len(ccards), "total_outstanding": money(cc_total)},
    }
    facts = [canonical_amount(x) for x in (savings_total, fd_total, loan_total, cc_total)] + [
        str(len(x)) for x in (accounts, fds, loans, dcards, ccards)
    ]
    return ToolResult.ok(data, facts=facts)
