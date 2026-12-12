"""Redaction, pre-speech checks and the language tracker: pure functions, no network."""

import pytest

from aus_agent.language import LanguageTracker, ReplyLanguage, detect
from aus_agent.safety.grounding import FALLBACK_EN, Grounding
from aus_agent.safety.numbers import canonical, figures, unit_values
from aus_agent.safety.redaction import redact

# --- redaction -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "leak"),
    [
        ("My OTP is 482913, unblock my card", "482913"),
        ("mera otp 4 8 2 9 1 3 hai", "4 8 2 9 1 3"),
        ("PIN 1234 hai mera", "1234"),
        ("CVV is 456", "456"),
        ("मेरा ओटीपी ४८२९१३ है", "482913"),
    ],
)
def test_secrets_are_redacted(text, leak):
    r = redact(text)
    assert leak not in r.text and "[redacted]" in r.text and r.secrets == 1


def test_long_numbers_keep_only_last4():
    r = redact("card 4321 0987 6543 2109 and account 2201234567890123")
    assert "4321098765432109" not in r.text.replace(" ", "")
    assert "[number ending 2109]" in r.text and "[number ending 0123]" in r.text


def test_ordinary_text_untouched():
    r = redact("Mera balance kitna hai? Account ending 4821.")
    assert r.text == "Mera balance kitna hai? Account ending 4821." and not r.changed


# --- figures --------------------------------------------------------------------------


def test_figures_in_indian_formats():
    nums, dates = figures("Balance ₹2,05,023.35 hai, rate 7.25% aur FD 27 May 2027 ko mature hogi.")
    assert {"205023.35", "7.25"} <= nums and dates == {"2027-05-27"}
    _, hindi_dates = figures("27 मई 2027 को")
    assert hindi_dates == {"2027-05-27"}
    assert canonical("500000.00") == "500000"
    assert unit_values("1 lakh or 1.5 lakh or 2 crore") == {"100000", "150000", "20000000"}


# --- pre-speech checks -------------------------------------------------------------------


def guard() -> Grounding:
    g = Grounding(kb_numbers={"2000"})
    g.add_facts(["205023.35", "2027-05-27", "7.75"])
    return g


def test_grounded_reply_passes():
    out = guard().check("Your balance is ₹2,05,023.35. Your FD matures on 27 May 2027.")
    assert not out.blocked


def test_whole_rupees_count_as_grounded():
    assert not guard().check("Aapka balance ₹2,05,023 hai.").blocked


def test_invented_figure_is_blocked():
    out = guard().check("The FD rate is 8.10%.")
    assert out.blocked and out.blocked[0][1] == ["ungrounded_number"]
    assert out.text == FALLBACK_EN


def test_invented_date_is_blocked():
    assert guard().check("It matures on 1 June 2027.").blocked


def test_success_claim_needs_a_successful_action():
    g = guard()
    assert g.check("Your card has been blocked.").blocked
    assert g.check("आपका card block हो गया है।").blocked
    assert not g.check("Verification ho gaya hai.").blocked
    g.successful_actions = 1
    assert not g.check("Your card has been blocked.").blocked


def test_server_sentences_pass_unchanged():
    g = guard()
    g.add_server_sentence("Done. Your debit card ending 6 2 6 0 is now temporarily blocked. "
                          "Your reference number is AUC261212123456.")  # fmt: skip
    assert not g.check("Done. Your debit card ending 6 2 6 0 is now temporarily blocked.").blocked


def test_long_digits_and_secret_echo_blocked_but_helpline_allowed():
    g = guard()
    assert "long_digits" in g.problems("Your card is 4321 0987 6543 2109.")
    assert "secret" in g.problems("Your OTP 482913 is noted.")
    assert not g.problems("Call 1800 1200 1200 any time.")


def test_other_scripts_blocked():
    assert "wrong_script" in guard().problems("શું બીજું મદદ કરું?")


def test_mostly_blocked_reply_falls_back():
    """Answer blocked, only a caveat left: say 'let me check' instead of a hollow reply."""
    out = guard().check("Minimum balance ₹9,99,999 hai. Terms profile par depend karte hain.")
    assert out.text == FALLBACK_EN


# --- language -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("What is my account balance?", ReplyLanguage.ENGLISH),
        ("मेरे account में कितना balance है?", ReplyLanguage.HINDI),
        ("Mera account balance kitna hai?", ReplyLanguage.HINGLISH),
    ],
)
def test_detect(text, lang):
    assert detect(text) is lang


def test_switch_needs_substance_or_an_explicit_request():
    t = LanguageTracker(ReplyLanguage.HINDI)
    assert not t.observe("OK")  # one borrowed word changes nothing
    assert t.current is ReplyLanguage.HINDI
    assert t.observe("Can you please tell me my balance?")
    assert t.current is ReplyLanguage.ENGLISH
    assert t.observe("Hindi mein baat karo")
    assert t.current is ReplyLanguage.HINDI
