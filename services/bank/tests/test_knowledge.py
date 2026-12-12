"""Rate lookups and passage search against the built knowledge base (kb/built)."""

import pytest

from aus_bank.audit.writer import InMemoryAuditWriter
from aus_bank.control.context import Session, ToolContext
from aus_bank.control.handlers.knowledge import get_rate, search_knowledge
from aus_bank.control.policy import load_policy
from aus_bank.knowledge.store import KnowledgeStore, parse_amount, parse_tenure_days
from aus_shared.api import TurnEvidence
from aus_shared.envelope import ReasonCode, ResultStatus

STORE = KnowledgeStore().load()


def ctx(settings) -> ToolContext:
    return ToolContext(
        session=Session("c", "AU-T", "eval_text"), evidence=TurnEvidence(),
        policy=load_policy(), settings=settings, audit=InMemoryAuditWriter(), knowledge=STORE,
    )  # fmt: skip


@pytest.mark.parametrize(
    ("text", "days"),
    [("1 year", 365), ("444 days", 444), ("18 months", 548), ("2 saal", 730), ("400 din", 400)],
)
def test_tenure_parsing(text, days):
    assert parse_tenure_days(text) == days


@pytest.mark.parametrize(
    ("text", "amount"), [("5 lakh", 500000), ("2 crore", 20000000), ("₹1,50,000", 150000)]
)
def test_amount_parsing(text, amount):
    assert parse_amount(text) == amount


def test_product_matching_prefers_the_longest_phrase():
    assert STORE.match_product("tax saver fd") == "Tax saver fixed deposit"
    assert STORE.match_product("FD") == "Fixed deposit"
    assert STORE.match_product("home loan prepayment") == "Home loan prepayment (floating rate)"
    assert STORE.match_product("सावधि जमा") == "Fixed deposit"


async def test_fd_rate_for_one_year_gives_regular_and_senior(settings):
    r = await get_rate(ctx(settings), {"product": "FD", "tenure": "1 year"})
    assert r.status is ResultStatus.OK
    values = {i["variant"]: i["value"] for i in r.data["rates"]}
    assert values == {"regular": "7.25", "senior citizen": "7.75"}
    assert "7.25" in r.facts and "2026-04-23" in r.facts
    assert r.data["caveat"]


async def test_fd_rate_without_tenure_asks_which_tenure(settings):
    r = await get_rate(ctx(settings), {"product": "fixed deposit"})
    assert r.status is ResultStatus.NEEDS_CLARIFICATION
    assert "1 year to 443 days" in r.options or any("444" in o for o in r.options)


async def test_senior_variant(settings):
    r = await get_rate(ctx(settings), {"product": "FD", "variant": "senior citizen",
                                       "tenure": "444 days"})  # fmt: skip
    assert [i["value"] for i in r.data["rates"]] == ["8.25"]


async def test_tax_saver_needs_no_tenure_question(settings):
    r = await get_rate(ctx(settings), {"product": "tax saver FD"})
    assert r.status is ResultStatus.OK


async def test_card_fee_asks_which_card(settings):
    r = await get_rate(ctx(settings), {"product": "debit card annual fee"})
    assert r.status is ResultStatus.NEEDS_CLARIFICATION
    r = await get_rate(ctx(settings), {"product": "debit card annual fee", "variant": "Royale"})
    assert r.data["rates"][0]["value"] == "0"


async def test_variant_words_never_pull_in_another_product(settings):
    """Regression, 12 Dec: 'Visa Gold' matched gold loan rates."""
    r = await get_rate(
        ctx(settings), {"product": "debit card", "variant": "Visa Gold", "tenure": "annual"}
    )
    assert r.status is ResultStatus.OK
    assert [(i["product"], i["value"]) for i in r.data["rates"]] == [
        ("Debit card annual fee", "249")
    ]


async def test_unknown_product_has_no_approved_content(settings):
    r = await get_rate(ctx(settings), {"product": "bitcoin"})
    assert r.reason is ReasonCode.NO_APPROVED_CONTENT


async def test_search_finds_lounge_access(settings):
    r = await search_knowledge(ctx(settings), {"query": "which card has airport lounge access"})
    assert r.status is ResultStatus.OK
    assert r.data["passages"][0]["id"] == "casa_td#airport-lounge-access"


async def test_search_understands_hindi_words(settings):
    r = await search_knowledge(ctx(settings), {"query": "kist missed"})
    assert any("emi" in p["id"] or "missed" in p["id"] for p in r.data["passages"])
