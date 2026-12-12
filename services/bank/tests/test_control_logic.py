"""Pure control-layer logic: no database."""

from datetime import date
from decimal import Decimal

import pytest

from aus_bank.audit.chain import link_hash, verify_chain
from aus_bank.control.actions import check_state, new_state
from aus_bank.control.confirmation import Reply, classify_reply, classify_text
from aus_bank.control.masking import mask_args, mask_text
from aus_bank.control.resolve import Candidate, resolve
from aus_bank.control.verification import factor_for_keypad, parse_dob
from aus_bank.core.derived import available_credit, fd_maturity_amount
from aus_shared.api import TurnEvidence
from aus_shared.auth import VerificationFactor
from aus_shared.banking import CardAction, CardChannel, CardKind
from aus_shared.envelope import ReasonCode, ResultStatus
from aus_shared.formatting import canonical_amount, format_inr, group_indian, spoken_date

# --- confirmation ---------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    ["yes", "Yes please", "haan", "haan kar do", "हाँ", "जी हाँ", "ठीक है", "theek hai",
     "go ahead", "ok do it", "bilkul", "sure"],
)  # fmt: skip
def test_clear_yes(text):
    assert classify_text(text) is Reply.YES


@pytest.mark.parametrize(
    "text",
    ["no", "nahi", "नहीं", "mat karo", "rehne do", "cancel", "no wait", "don't do it",
     "मत करो"],
)  # fmt: skip
def test_clear_no(text):
    assert classify_text(text) is Reply.NO


@pytest.mark.parametrize(
    "text",
    ["haan nahi", "yes but which card?", "kaunsa card?", "hmm", "", "karo", "haan lekin pehle",
     "what?"],
)  # fmt: skip
def test_mixed_or_hedged_replies_are_unclear(text):
    assert classify_text(text) is Reply.UNCLEAR


def test_keypad_press_wins_over_speech():
    assert classify_reply(TurnEvidence(last_user_transcript="nahi", keypad_digit="1")) is Reply.YES
    assert classify_reply(TurnEvidence(last_user_transcript="haan", keypad_digit="2")) is Reply.NO


# --- audit chain ------------------------------------------------------------------


def _chain(n: int, salt: bytes = b"s") -> list[dict]:
    events, prev = [], None
    for i in range(1, n + 1):
        e = {
            "interaction_id": "AU-1",
            "seq": i,
            "ts": f"2026-12-12T10:00:0{i}",
            "actor": "agent",
            "type": "tool.requested",
            "tool": "get_rate",
            "args_masked": {"product": "fd"},
        }
        e["prev_hash"] = prev
        e["hash"] = link_hash(salt, prev, e)
        prev = e["hash"]
        events.append(e)
    return events


def test_intact_chain_verifies():
    assert verify_chain(b"s", _chain(4)) == (True, None)


def test_edited_event_breaks_the_chain():
    events = _chain(4)
    events[1]["args_masked"] = {"product": "home loan"}
    assert verify_chain(b"s", events) == (False, 2)


def test_deleted_event_breaks_the_chain():
    events = _chain(4)
    del events[2]
    assert verify_chain(b"s", events) == (False, 4)


def test_chain_needs_the_server_salt():
    assert verify_chain(b"other", _chain(3)) == (False, 1)


# --- masking -----------------------------------------------------------------------


def test_masking_keeps_last4_and_redacts_answers():
    assert mask_text("card 4321098765432109") == "card XXXXXXXXXXXX2109"
    assert mask_text("ending 4821, 1 year") == "ending 4821, 1 year"
    assert mask_args({"value": "23041987", "otp": "123456", "card_hint": "4821"}) == {
        "value": "[redacted]", "otp": "[redacted]", "card_hint": "4821"
    }  # fmt: skip


# --- product resolution --------------------------------------------------------------

ACCOUNTS = [
    Candidate("savings", "2000000000002752", "2752", "Digital"),
    Candidate("savings", "2000000000003924", "3924", "Vikaas"),
]
CARDS = [
    Candidate("debit", "DC-1", "5521", "RuPay Platinum"),
    Candidate("credit", "CC-1", "8520", "ixigo AU"),
]


def test_no_hint_with_several_accounts_means_ask():
    assert len(resolve(ACCOUNTS, None)) == 2


def test_hints_pick_one():
    assert resolve(ACCOUNTS, "ending 3924")[0].label == "Vikaas"
    assert resolve(ACCOUNTS, "digital wala")[0].last4 == "2752"
    assert resolve(CARDS, "credit card")[0].kind == "credit"
    assert resolve(CARDS, "mera ixigo card")[0].key == "CC-1"


def test_digits_that_match_nothing_find_nothing():
    assert resolve(ACCOUNTS, "ending 9999") == []


def test_unhelpful_words_fall_back_to_all():
    assert len(resolve(ACCOUNTS, "mera wala")) == 2


# --- verification parsing -----------------------------------------------------------


def test_dob_formats():
    assert parse_dob("23041987") == date(1987, 4, 23)
    assert parse_dob("23/04/1987") == date(1987, 4, 23)
    assert parse_dob("1987-04-23") == date(1987, 4, 23)
    assert parse_dob("31021987") is None  # 31 February
    assert parse_dob("abc") is None


def test_keypad_length_decides_the_factor():
    assert factor_for_keypad("23041987") is VerificationFactor.DATE_OF_BIRTH
    assert factor_for_keypad("4821") is VerificationFactor.DEBIT_CARD_LAST4
    assert factor_for_keypad("123") is None


# --- card state rules -----------------------------------------------------------------

ACTIVE_DEBIT = {"status": "active", "ecom_on": True, "pos_on": True, "atm_on": False}


def test_valid_actions_pass():
    assert check_state(CardAction.BLOCK_TEMPORARY, CardKind.DEBIT, ACTIVE_DEBIT, None) is None
    assert check_state(CardAction.CHANNEL_ON, CardKind.DEBIT, ACTIVE_DEBIT, CardChannel.ATM) is None


def test_already_done_is_reported_not_repeated():
    r = check_state(CardAction.CHANNEL_ON, CardKind.DEBIT, ACTIVE_DEBIT, CardChannel.ECOM)
    assert r.reason is ReasonCode.ALREADY_DONE
    r = check_state(CardAction.UNBLOCK, CardKind.DEBIT, ACTIVE_DEBIT, None)
    assert r.reason is ReasonCode.ALREADY_DONE


def test_permanent_block_is_final():
    card = {**ACTIVE_DEBIT, "status": "perm_blocked"}
    r = check_state(CardAction.UNBLOCK, CardKind.DEBIT, card, None)
    assert r.status is ResultStatus.DENIED and r.reason is ReasonCode.CARD_PERMANENTLY_BLOCKED


def test_channel_controls_are_debit_only_and_need_an_active_card():
    credit = {"status": "active"}
    r = check_state(CardAction.CHANNEL_OFF, CardKind.CREDIT, credit, CardChannel.ECOM)
    assert r.reason is ReasonCode.NOT_SUPPORTED
    blocked = {**ACTIVE_DEBIT, "status": "temp_blocked"}
    r = check_state(CardAction.CHANNEL_ON, CardKind.DEBIT, blocked, CardChannel.ATM)
    assert r.reason is ReasonCode.CARD_BLOCKED


def test_new_state():
    assert new_state(CardAction.BLOCK_TEMPORARY, None) == {"status": "temp_blocked"}
    assert new_state(CardAction.CHANNEL_OFF, CardChannel.ECOM) == {"ecom_on": False}


# --- money and dates ---------------------------------------------------------------------


def test_indian_grouping():
    assert group_indian(1234567) == "12,34,567"
    assert group_indian(999) == "999"
    assert format_inr(Decimal("205023.35")) == "₹2,05,023.35"
    assert format_inr(500000) == "₹5,00,000"
    assert canonical_amount(Decimal("500000.00")) == "500000"
    assert spoken_date(date(2027, 5, 27)) == "27 May 2027"


def test_derived_figures():
    one_year = fd_maturity_amount(Decimal("100000"), Decimal("7.25"), date(2026, 1, 1),
                                  date(2027, 1, 1))  # fmt: skip
    assert Decimal("107400") < one_year < Decimal("107500")  # 7.25% compounded quarterly
    assert available_credit(Decimal("200000"), Decimal("31448.83")) == Decimal("168551.17")
    assert available_credit(Decimal("100"), Decimal("150")) == Decimal("0.00")
