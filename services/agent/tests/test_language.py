"""Preview languages (decision 85): tracker, translation checks, digits in any script, guard."""

import asyncio

import httpx
import pytest
from pydantic import SecretStr

from aus_agent.config import AgentSettings
from aus_agent.language import (
    LanguageTracker,
    ReplyLanguage,
    from_preference,
    requested,
    speech_code,
)
from aus_agent.safety.grounding import FALLBACK_EN, Grounding, normalise
from aus_agent.safety.numbers import ascii_digits, figures
from aus_agent.safety.redaction import redact
from aus_agent.translate import Translator, keeps_figures
from aus_agent.voice.processors import fallback_sentence

R = ReplyLanguage
TAMIL = "஀-௿"


# --- tracker -------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("said", "lang"),
    [
        ("Tamil mein baat karo", R.TAMIL),
        ("तमिल में बात करो", R.TAMIL),  # how the Hindi speech model writes it
        ("தமிழில் பேசுங்கள்", R.TAMIL),  # in Tamil: "please speak in Tamil"
        ("can you speak Punjabi?", R.PUNJABI),
        ("मराठीत बोला", R.MARATHI),
        ("Kannada", R.KANNADA),
        ("English please", R.ENGLISH),
        ("ஆங்கிலத்தில் பேசுங்கள்", R.ENGLISH),  # back to English, said in Tamil
    ],
)
def test_a_language_asked_for_by_name(said, lang):
    assert requested(said) is lang


@pytest.mark.parametrize(
    "said",
    [
        "mujhe english nahi aati",  # names English, does not ask for it
        "Tamil Nadu mein mera branch hai",  # a place, not a language
        "तमिलनाडु में branch",
        "Hindi nahi Tamil mein bolo",  # two names: not sure which, so no switch
        "Malayalam please",  # not offered
    ],
)
def test_not_a_language_request(said):
    assert requested(said) is None


def test_a_preview_language_is_left_only_on_request():
    t = LanguageTracker()
    assert t.observe("Tamil mein baat karo") and t.current is R.TAMIL
    # Tamil or English words alone never switch away: only a request does.
    assert not t.observe("என் account balance என்ன?") and t.current is R.TAMIL
    assert not t.observe("what is my balance please tell me") and t.current is R.TAMIL
    assert t.observe("Hindi mein baat karo") and t.current is R.HINDI
    assert {"ta-IN", "hi-IN"} <= t.seen


def test_core_languages_still_follow_the_caller():
    t = LanguageTracker()
    assert t.observe("What is my account balance?") and t.current is R.ENGLISH
    assert t.observe("mera balance kitna hai batao") and t.current is R.HINGLISH
    # A preview language is never detected from the words alone, only asked for.
    t.observe("என் account balance என்ன சொல்லுங்கள்")
    assert t.current is not R.TAMIL


def test_preferred_language_from_the_bank_record():
    assert from_preference("ta-IN") is R.TAMIL
    assert from_preference("pa") is R.PUNJABI
    assert from_preference("Gujarati") is R.GUJARATI
    # Core preferences keep today's Hinglish start; unknown values are ignored.
    assert from_preference("hinglish") is None
    assert from_preference("en-IN") is None
    assert from_preference("malayalam") is None
    assert from_preference(None) is None
    t = LanguageTracker(R.KANNADA)
    assert t.current is R.KANNADA and "kn-IN" in t.seen


def test_speech_code_keeps_core_languages_on_the_hindi_model():
    assert speech_code(R.ENGLISH) == speech_code(R.HINGLISH) == "hi-IN"
    assert speech_code(R.TELUGU) == "te-IN"


# --- digits in any script --------------------------------------------------------------
def test_every_indian_digit_set_reads_as_0_to_9():
    assert ascii_digits("४७६१ ੪੭੬੧ ௪௭௬௧ ౪౭౬౧ ৪৭৬১ ૪૭૬૧ ೪೭೬೧") == " ".join(["4761"] * 7)


@pytest.mark.parametrize(
    "said",
    ["OTP ੧੨੩੪੫੬ hai", "my OTP is ௧௨௩௪௫௬", "ஓடிபி ௧௨௩௪௫௬", "ఓటీపీ 123456", "pin ৪৩২১"],
)
def test_codes_are_redacted_in_any_script(said):
    red = redact(said)
    assert red.secrets == 1 and "[redacted]" in red.text
    assert not any(ch.isdigit() for ch in red.text.replace("[redacted]", ""))


def test_long_numbers_in_tamil_digits_keep_only_the_ending():
    red = redact("card ௪௩௨௧ ௦௯௮௭ ௬௫௪௩ ௨௧௦௯")
    assert red.text == "card [number ending 2109]"


def test_figures_in_tamil_digits_are_found():
    nums, _ = figures("உங்கள் balance ₹௨,௦௫,௦௨௩.௫௦")
    assert "205023.5" in nums


# --- pre-speech checks -----------------------------------------------------------------
def test_a_preview_script_is_allowed_only_for_its_language():
    g = Grounding()
    tamil = "உங்கள் account சரி."
    assert "wrong_script" in g.problems(tamil)
    g.use_language(TAMIL, preview=True)
    assert "wrong_script" not in g.problems(tamil)
    assert "wrong_script" in g.problems("మీ account సరే.")  # Telugu, while Tamil is in use


def test_in_a_preview_language_an_action_statement_waits_for_success():
    g = Grounding()
    g.use_language(TAMIL, preview=True)
    assert "unearned_success" in g.problems("உங்கள் debit card block செய்யப்பட்டது.")
    assert "unearned_success" not in g.problems("உங்கள் debit card-ஐ block செய்யவா?")
    g.successful_actions = 1
    assert "unearned_success" not in g.problems("உங்கள் debit card block செய்யப்பட்டது.")


def test_normalise_keeps_vowel_signs_of_every_indian_script():
    assert normalise("தமிழில் பேசுங்கள்!") == "தமிழில் பேசுங்கள்"


def test_fallback_is_translated_from_english_for_preview_languages():
    assert fallback_sentence(R.TAMIL) == FALLBACK_EN
    assert fallback_sentence(R.HINGLISH) != FALLBACK_EN
    out = Grounding().check("Your balance is ₹99,999.", fallback="ஒரு நிமிடம்.")
    assert out.text == "ஒரு நிமிடம்."


# --- translation -------------------------------------------------------------------------
def test_figures_must_survive_translation():
    src = "Your debit card ending 4 7 6 1 is blocked. Reference AU-20261215-0042."
    good = "4 7 6 1 இல் முடியும் உங்கள் debit card block. Reference AU-20261215-0042."
    joined = "4761 இல் முடியும் உங்கள் debit card block. Reference AU-20261215-0042."
    native = "௪ ௭ ௬ ௧ இல் முடியும் debit card block. Reference AU-20261215-0042."
    assert keeps_figures(src, good) and keeps_figures(src, joined) and keeps_figures(src, native)
    assert not keeps_figures(src, "4 7 6 2 இல் முடியும். Reference AU-20261215-0042.")
    assert not keeps_figures(src, "4 7 6 1 இல் முடியும்.")  # reference lost


def _translator(reply, delay: float = 0.0, timeout: float = 1.0) -> tuple[Translator, list]:
    seen: list[dict] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.read().decode())
        if delay:
            await asyncio.sleep(delay)
        return httpx.Response(200, json={"translated_text": reply})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return Translator("key", timeout=timeout, client=client), seen


async def test_translation_is_used_and_cached():
    t, seen = _translator("உங்கள் balance ₹௫,௦௦௦.")
    assert await t.to("Your balance is ₹5,000.", R.TAMIL) == "உங்கள் balance ₹5,000."
    assert await t.to("Your balance is ₹5,000.", R.TAMIL) == "உங்கள் balance ₹5,000."
    assert len(seen) == 1 and t.fallbacks == 0


async def test_a_translation_that_changes_a_figure_is_not_spoken():
    t, _ = _translator("உங்கள் balance ₹50,000.")
    assert await t.to("Your balance is ₹5,000.", R.TAMIL) == "Your balance is ₹5,000."
    assert t.fallbacks == 1


async def test_a_slow_translation_falls_back_to_english():
    t, _ = _translator("ஒரு நிமிடம்.", delay=0.3, timeout=0.05)
    assert await t.to("One moment.", R.TAMIL) == "One moment."
    assert t.fallbacks == 1


async def test_core_languages_are_never_translated():
    t, seen = _translator("x")
    assert await t.to("One moment.", R.HINGLISH) == "One moment."
    assert await t.to("One moment.", R.ENGLISH) == "One moment."
    assert seen == []


# --- voice call: a switch moves speech-to-text and the voice ----------------------------
class _Bank:
    async def event(self, *args, **kwargs) -> None:
        pass

    async def turn(self, *args, **kwargs) -> None:
        pass


async def test_a_language_request_moves_speech_settings():
    from aus_agent.voice.call import VoiceCall
    from aus_shared.events import CallChannel

    settings = AgentSettings(_env_file=None, sarvam_api_key=SecretStr(""))
    call = VoiceCall(_Bank(), settings, "c1", None, CallChannel.BROWSER)
    note = await call.on_caller_words(redact("Tamil mein baat karo"))
    assert note and "Tamil" in note
    stt, tts = call.take_speech_switch()
    assert str(stt.language) == "ta-IN"
    # Same voice, new language: the caller never hears a different person.
    assert str(tts.language) == "ta-IN" and tts.voice == settings.sarvam_voice
    assert call.take_speech_switch() is None  # sent once
    assert call.guard.preview and call.guard.extra_script == TAMIL
    # Back to Hinglish: the Hindi model, same voice.
    await call.on_caller_words(redact("Hindi mein baat karo"))
    stt, tts = call.take_speech_switch()
    assert str(stt.language) == "hi-IN" and tts.voice == settings.sarvam_voice
    assert not call.guard.preview
    # English after Hindi stays on the same model and voice: nothing to send.
    await call.on_caller_words(redact("English please"))
    assert call.take_speech_switch() is None
    await call._close_transcript()


async def test_keypad_sentences_stay_in_english():
    """Measured 15 Dec: a Punjabi translation said 'press 1' for no. Keys are never translated."""
    t, seen = _translator("ஒரு நிமிடம்.")
    out = await t.to("One moment. Say yes or no, or press 1 for yes and 2 for no.", R.TAMIL)
    assert out == "ஒரு நிமிடம். Say yes or no, or press 1 for yes and 2 for no."
    assert len(seen) == 1 and "press" not in seen[0]


def test_read_backs_are_never_translated():
    from aus_agent.brain.agent import is_readback
    from aus_shared.envelope import ResultStatus, ToolResult
    from aus_shared.tools import ToolName

    ok = ToolResult(status=ResultStatus.OK, say="To confirm: block your debit card?")
    assert is_readback(ToolName.PREPARE_CARD_ACTION, ok)
    assert not is_readback(ToolName.CONFIRM_CARD_ACTION, ok)


def test_card_endings_are_reworded_before_translation():
    from aus_agent.translate import for_translation

    assert for_translation("Your debit card ending 4 7 6 1 is blocked.") == (
        "Your debit card with last digits 4 7 6 1 is blocked."
    )
    assert for_translation("Savings account ending in 0193.") == (
        "Savings account with last digits 0193."
    )
    assert for_translation("Thank you for calling, ending the call now.") == (
        "Thank you for calling, ending the call now."
    )


async def test_the_reworded_sentence_is_what_gets_translated():
    t, seen = _translator("4 7 6 1 ...")
    await t.to("Your debit card ending 4 7 6 1 is blocked.", R.TAMIL)
    assert "with last digits 4 7 6 1" in seen[0] and "ending" not in seen[0]
