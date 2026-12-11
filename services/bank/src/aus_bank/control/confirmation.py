"""Decide yes / no / unclear from the caller's raw words. Phase 3.

The LLM never asserts consent. Pipeline code attaches the caller's last transcript and whether
the read-back finished playing; this module decides with fixed word lists for English, Hindi
(Devanagari and Roman) and Hinglish. Anything unclear is `unclear`, never `yes`.
"""

from enum import StrEnum

from aus_shared.api import TurnEvidence


class Reply(StrEnum):
    YES = "yes"
    NO = "no"
    UNCLEAR = "unclear"


def classify_reply(evidence: TurnEvidence) -> Reply:
    raise NotImplementedError("Phase 3")
