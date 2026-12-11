import json
from decimal import Decimal

import pytest

from aus_mockdata.kb import KbError, build, slugify, split_passages, validate_rates
from aus_mockdata.rates import RateRow, fd_rate, load_rates


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("kb")
    report = build(built=out)
    return out, report


def test_build_produces_every_artefact(built):
    out, report = built
    for name in ("rates.csv", "rates_at_a_glance.md", "passages.jsonl", "products.csv",
                 "glossary.csv"):  # fmt: skip
        assert (out / name).exists(), name
    assert report.passages > 40 and report.rates > 60


def test_knowledge_base_fits_a_cached_prompt(built):
    """Decision 46: under about 40K tokens, the whole KB goes in the cached system prompt."""
    _, report = built
    assert report.tokens_estimate < 40_000


def test_every_passage_is_labelled_and_identified(built):
    out, _ = built
    passages = [
        json.loads(line) for line in (out / "passages.jsonl").read_text("utf-8").splitlines()
    ]
    ids = [p["passage_id"] for p in passages]
    assert len(ids) == len(set(ids))
    assert {p["document"] for p in passages} == {
        "casa_td", "assets", "mf_insurance_3in1", "rates_at_a_glance"
    }  # fmt: skip
    assert all(
        p["text"].strip() and p["summary_en"]
        for p in passages
        if p["document"] != "rates_at_a_glance"
    )


def test_rendered_rates_carry_the_simulated_banner(built):
    out, _ = built
    assert "SIMULATED" in (out / "rates_at_a_glance.md").read_text("utf-8")


def test_fd_lookup_returns_exactly_one_rate_per_tenure():
    rates = load_rates()
    assert fd_rate(rates, 444, senior=False) == Decimal("7.75")
    assert fd_rate(rates, 444, senior=True) == Decimal("8.25")
    assert fd_rate(rates, 365, senior=False) == Decimal("7.25")


def _row(id_, lo, hi):
    return RateRow(id_, "fd_interest", "Fixed deposit", "regular", lo, hi, 1000, None,
                   Decimal("7"), Decimal("7"), "% p.a.", "2026-04-23", "")  # fmt: skip


def test_overlapping_tenures_are_rejected():
    with pytest.raises(KbError, match="overlap"):
        validate_rates([_row("A", 365, 444), _row("B", 444, 730)])


def test_slugify_matches_product_sources():
    assert slugify("AU Basic Savings Account (BSBDA)") == "au-basic-savings-account-bsbda"
    assert slugify("3-in-1 account") == "3-in-1-account"


def test_empty_section_is_rejected():
    with pytest.raises(KbError, match="empty"):
        split_passages("doc", "# T\n\n## Filled\n\ntext\n\n## Empty\n")
