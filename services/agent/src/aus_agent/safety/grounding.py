"""Pre-speech checks on every sentence the agent is about to say.

1. Grounded figures: every amount, rate, count and date comes from this call's tool facts,
   a server-written sentence, or the approved knowledge base.
2. No unearned success claim: "blocked", "ho gaya" and the like only after a successful action.
3. No run of 9 or more digits, apart from the published helpline.
4. No OTP, PIN or CVV being repeated back.

Server-written sentences (`say`) pass unchanged. A failing sentence is dropped; if nothing is
left, a neutral fallback is spoken. See docs/design/control-layer.md, "Pre-speech checks".
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from aus_agent.safety.numbers import canonical, figures, figures_with_units
from aus_agent.safety.redaction import SECRET_WORD

HELPLINES = {"180012001200", "1800120012000", "18002666677"}
SMALL_NUMBERS = {str(n) for n in range(13)}  # counts, keypad keys, "8 digits", months

_SENTENCE = re.compile(r"(?<=[.!?।])\s+")
# Scripts other than Latin and Devanagari: Bengali to Sinhala, Arabic, CJK. The benchmarked
# languages never need them, and an LLM slipping into one mid-reply is a known glitch.
_OTHER_SCRIPT = re.compile(r"[ঀ-෿؀-ۿ぀-ヿ一-鿿]")
_LONG_DIGITS = re.compile(r"\d(?:[\s-]?\d){8,}")
_SECRET_ECHO = re.compile(rf"{SECRET_WORD}[^\d]{{0,25}}\d(?:[\s-]?\d){{2,7}}", re.I)
_HELPLINE_TEXT = re.compile(r"1800[\s-]?1200[\s-]?1200|1800[\s-]?26[\s-]?66677")
_SUCCESS = [
    re.compile(
        r"\b(?:has been|have been|is now|was|successfully|now)\s+(?:temporarily\s+|permanently\s+)?"
        r"(?:blocked|unblocked|switched (?:off|on)|turned (?:off|on)|disabled|enabled|"
        r"activated|deactivated|transferred)\b",
        re.I,
    ),
    re.compile(r"^\W*done\b", re.I),
    re.compile(
        r"(?:\b(?:block|blocked|unblock|band|chalu|on|off)\b|ब्लॉक|अनब्लॉक|बंद|चालू)"
        r"[^.।!?]{0,20}?(?:ho gaya|ho gayi|kar diya|kar di|हो गया|हो गई|कर दिया|कर दी)",
        re.I,
    ),
]

FALLBACK_EN = "Let me check that for you once more."
FALLBACK_HI = "एक second, मैं यह दोबारा check करती हूँ।"


def normalise(text: str) -> str:
    return re.sub(r"[^\wऀ-ॿ]+", " ", text.lower()).strip()


def split_sentences(text: str) -> list[str]:
    return [s for s in _SENTENCE.split(text.strip()) if s.strip()]


@dataclass
class Grounding:
    """Allowed figures for one call. Facts accumulate as tools return."""

    kb_numbers: set[str] = field(default_factory=set)
    facts: set[str] = field(default_factory=set)
    dates: set[str] = field(default_factory=set)
    server_sentences: list[str] = field(default_factory=list)
    successful_actions: int = 0
    other_scripts_allowed: bool = False  # set when the caller speaks a regional language

    def add_facts(self, facts: list[str]) -> None:
        for f in facts:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", f):
                self.dates.add(f)
                y, m, d = f.split("-")
                self.facts |= {y, str(int(d)), str(int(m))}
            else:
                self.facts.add(canonical(f))
                try:  # amounts are often said in whole rupees
                    self.facts.add(canonical(Decimal(canonical(f)).to_integral_value()))
                    self.facts.add(canonical(int(Decimal(canonical(f)))))
                except InvalidOperation:
                    pass

    def add_passage_text(self, text: str) -> None:
        """Approved passages returned by a search: their figures, lakh/crore included."""
        self.facts |= figures_with_units(text)

    def add_server_sentence(self, text: str) -> None:
        self.server_sentences.append(normalise(text))
        nums, dates = figures(text)
        self.facts |= nums
        self.dates |= dates

    # --- checks --------------------------------------------------------------
    def problems(self, sentence: str) -> list[str]:
        if normalise(sentence) and any(normalise(sentence) in s for s in self.server_sentences):
            return []
        found = []
        if _OTHER_SCRIPT.search(sentence) and not self.other_scripts_allowed:
            found.append("wrong_script")
        if _SECRET_ECHO.search(sentence):
            found.append("secret")
        for m in _LONG_DIGITS.finditer(sentence):
            if re.sub(r"\D", "", m.group()) not in HELPLINES:
                found.append("long_digits")
        if self.successful_actions == 0 and any(p.search(sentence) for p in _SUCCESS):
            found.append("unearned_success")
        nums, dates = figures(_HELPLINE_TEXT.sub(" ", sentence))
        allowed = self.facts | self.kb_numbers | SMALL_NUMBERS | HELPLINES
        if any(n not in allowed for n in nums):
            found.append("ungrounded_number")
        if any(d not in self.dates for d in dates):
            found.append("ungrounded_date")
        return found

    def check(self, text: str, hindi: bool = False) -> "GuardOutcome":
        kept, blocked = [], []
        for sentence in split_sentences(text):
            issues = self.problems(sentence)
            if issues:
                blocked.append((sentence, issues))
            else:
                kept.append(sentence)
        # A reply that lost its substance (say, the answer blocked and only a caveat left) is
        # worse than an honest "let me check": fall back when blocked sentences dominate.
        if blocked and len(kept) <= len(blocked):
            kept = [FALLBACK_HI if hindi else FALLBACK_EN]
        return GuardOutcome(text=" ".join(kept), blocked=blocked)


@dataclass
class GuardOutcome:
    text: str
    blocked: list[tuple[str, list[str]]]
