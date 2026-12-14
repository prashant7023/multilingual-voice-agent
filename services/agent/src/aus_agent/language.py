"""Reply-language tracker.

Follows the caller, but switches only on an explicit request ("English please", "Hindi mein")
or a substantive utterance (3 or more words) in another language, never on one borrowed word.
Hinglish gets Hinglish. Server-written sentences use Hindi for Hindi and Hinglish callers.
"""

import re
from enum import StrEnum


class ReplyLanguage(StrEnum):
    ENGLISH = "en-IN"
    HINDI = "hi-IN"
    HINGLISH = "hi-IN-mixed"


HINDI_ROMAN = {
    "hai", "hain", "haan", "nahi", "nahin", "kya", "mera", "meri", "mere", "mujhe", "kitna",
    "kitni", "kitne", "batao", "bataiye", "karo", "kar", "chahiye", "aur", "ka", "ki", "ke",
    "se", "mein", "ho", "gaya", "gayi", "wala", "wali", "kab", "kaise", "kyun", "theek", "ji",
    "aap", "aapka", "aapke", "hum", "main", "raha", "rahi", "tha", "thi", "kuch", "abhi",
    "kaunsa", "dijiye", "kijiye", "bhi", "toh", "na", "par", "pe", "sab", "koi",
}  # fmt: skip
_EXPLICIT_EN = re.compile(r"\b(?:in )?english\b|angrezi|इंग्लिश|अंग्रेज़ी|अंग्रेजी", re.I)
_EXPLICIT_HI = re.compile(r"\bhindi\b|हिंदी|हिन्दी", re.I)
_WORD = re.compile(r"[A-Za-z']+|[ऀ-ॿ]+")

NOTES = {
    ReplyLanguage.ENGLISH: "The caller is speaking English. Reply in English.",
    ReplyLanguage.HINDI: "The caller is speaking Hindi. Reply in Hindi (Devanagari), keeping "
    "banking terms in English.",
    ReplyLanguage.HINGLISH: "The caller is speaking Hinglish. Reply in Hinglish: Hindi in "
    "Devanagari with banking terms in English.",
}


def detect(text: str) -> ReplyLanguage | None:
    words = _WORD.findall(text)
    if not words:
        return None
    devanagari = sum(1 for w in words if re.match(r"[ऀ-ॿ]", w))
    latin = [w.lower() for w in words if re.match(r"[A-Za-z]", w)]
    if devanagari and devanagari >= len(latin):
        return ReplyLanguage.HINDI
    hindi_hits = sum(1 for w in latin if w in HINDI_ROMAN)
    if hindi_hits >= 2 or (latin and hindi_hits / len(latin) >= 0.25):
        return ReplyLanguage.HINGLISH
    return ReplyLanguage.ENGLISH


class LanguageTracker:
    def __init__(self, initial: ReplyLanguage = ReplyLanguage.HINGLISH) -> None:
        self.current = initial
        self.switches = 0
        self.seen: set[str] = set()  # reply languages used on this call, for the record

    def observe(self, transcript: str) -> bool:
        """Update from a caller utterance. Returns True when the reply language changed."""
        wants_en = bool(_EXPLICIT_EN.search(transcript))
        wants_hi = bool(_EXPLICIT_HI.search(transcript))
        if wants_en != wants_hi and re.search(r"please|mein|में|baat|बात|speak|talk|bolo|बोल",
                                               transcript, re.I):  # fmt: skip
            new = ReplyLanguage.ENGLISH if wants_en else ReplyLanguage.HINDI
            self.seen.add(new.value)
        else:
            detected = detect(transcript)
            substantive = len(_WORD.findall(transcript)) >= 3
            if detected is None or not substantive:
                return False
            new = detected
        self.seen.add(new.value)
        if new != self.current:
            self.current = new
            self.switches += 1
            return True
        return False

    @property
    def note(self) -> str:
        return NOTES[self.current]
