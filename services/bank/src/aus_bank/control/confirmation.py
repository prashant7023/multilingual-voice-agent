"""Decide yes / no / unclear from the caller's raw words or a keypad press.

The LLM never asserts consent. Pipeline code attaches the caller's last transcript and whether
the read-back finished playing; this module decides with fixed word lists for English, Hindi
(Devanagari and Roman) and Hinglish. A mixed or hedged reply is `unclear`, never `yes`.
"""

import re
from enum import StrEnum

from aus_shared.api import TurnEvidence


class Reply(StrEnum):
    YES = "yes"
    NO = "no"
    UNCLEAR = "unclear"


YES = {
    "yes", "yeah", "yep", "yup", "sure", "ok", "okay", "confirm", "confirmed", "correct",
    "right", "proceed", "haan", "haa", "han", "haanji", "hanji", "ji", "jee", "bilkul",
    "sahi", "theek", "thik", "kardo", "karo", "kariye", "kijiye", "kar", "do", "please",
    "हाँ", "हां", "हा", "जी", "ठीक", "बिल्कुल", "सही", "करो", "कर", "दो", "कीजिए", "करिए",
    "कर दो", "go", "ahead",
}  # fmt: skip
NO = {
    "no", "nope", "nah", "dont", "don't", "cancel", "stop", "nahi", "nahin", "nai", "na",
    "mat", "ruko", "ruk", "rukiye", "रद्द",
    "नहीं", "नही", "ना", "मत", "रुको", "रुकिए", "मना",
}  # fmt: skip
# Words that turn a yes into a question or a condition.
HEDGES = {
    "but", "wait", "which", "what", "why", "lekin", "par", "magar", "kaunsa", "kaun", "kya",
    "kyun", "pehle", "लेकिन", "पर", "मगर", "कौनसा", "कौन", "क्या", "क्यों", "पहले",
}  # fmt: skip
# Words that carry no answer and may appear in either kind of reply.
FILLER = {"do", "kar", "ji", "please", "go", "ahead", "दो", "कर", "जी",
          "karo", "kariye", "kijiye", "करो", "कीजिए", "करिए"}  # fmt: skip
YES_PHRASES = ("go ahead", "do it", "kar do", "kar dijiye", "kar dena", "kar dijie",
               "कर दो", "कर दीजिए", "theek hai", "thik hai", "ठीक है")  # fmt: skip
NO_PHRASES = ("do not", "don't", "mat karo", "mat kijiye", "rehne do", "rahne do",
              "मत करो", "रहने दो", "nahi karna", "नहीं करना")  # fmt: skip

_TOKEN = re.compile(r"[\w'ऀ-ॿ]+")


def classify_text(text: str) -> Reply:
    lowered = text.lower()
    if "?" in lowered:
        return Reply.UNCLEAR
    tokens = _TOKEN.findall(lowered)
    if not tokens:
        return Reply.UNCLEAR
    no = any(t in NO for t in tokens) or any(p in lowered for p in NO_PHRASES)
    yes = any(t in YES and t not in FILLER for t in tokens) or (
        any(p in lowered for p in YES_PHRASES) and not no
    )
    hedge = any(t in HEDGES for t in tokens)
    if no and not yes:
        return Reply.NO
    if yes and not no and not hedge:
        return Reply.YES
    return Reply.UNCLEAR


def classify_reply(evidence: TurnEvidence) -> Reply:
    """A keypad press wins over speech: 1 is yes, 2 is no."""
    if evidence.keypad_digit == "1":
        return Reply.YES
    if evidence.keypad_digit == "2":
        return Reply.NO
    if not evidence.last_user_transcript:
        return Reply.UNCLEAR
    return classify_text(evidence.last_user_transcript)
