"""Reply-language tracker. Phase 4.

Follows the caller, but switches only on a substantive utterance in another language or an
explicit request ("English please"), never on one borrowed word. Hinglish gets Hinglish.
"""

from enum import StrEnum


class ReplyLanguage(StrEnum):
    ENGLISH = "en-IN"
    HINDI = "hi-IN"
    HINGLISH = "hi-IN-mixed"


class LanguageTracker:
    def __init__(self, initial: ReplyLanguage = ReplyLanguage.HINGLISH) -> None:
        self.current = initial

    def observe(self, transcript: str, detected: str | None) -> ReplyLanguage:
        raise NotImplementedError("Phase 4")
