"""Builds the system prompt: rules plus the approved knowledge base (decision 46).

The result is byte-stable for a given set of files, so the LLM provider's prompt cache holds.
Per-call notes (recognised caller, language) go in later messages, never in this prefix.
Rates are not included: figures come from `get_rate`, so each one is checkable.
"""

import json
from functools import lru_cache
from pathlib import Path

from aus_agent.config import REPO_ROOT
from aus_agent.safety.numbers import figures_with_units

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "system.md"
PASSAGES_PATH = REPO_ROOT / "kb" / "built" / "passages.jsonl"
PROMPT_DOCUMENTS = ("casa_td", "assets", "mf_insurance_3in1")


def _passages() -> list[dict]:
    with PASSAGES_PATH.open(encoding="utf-8") as f:
        return [
            p
            for line in f
            if line.strip()
            if (p := json.loads(line))["document"] in PROMPT_DOCUMENTS
        ]


@lru_cache
def system_prompt() -> str:
    rules = PROMPT_PATH.read_text(encoding="utf-8").strip()
    blocks = [f"[{p['passage_id']}]\n{p['text']}" for p in _passages()]
    return (
        f"{rules}\n\n# APPROVED CONTENT\nSimulated, illustrative content for this demo. "
        "Cite nothing else.\n\n" + "\n\n".join(blocks)
    )


@lru_cache
def kb_numbers() -> frozenset[str]:
    """Every figure that appears in the approved content: the grounding check accepts them."""
    text = "\n".join(p["text"] for p in _passages())
    return frozenset(figures_with_units(text))


def call_note(recognised: bool) -> str:
    if recognised:
        return (
            "Call context: the caller is calling from a registered mobile number. They are not "
            "verified yet."
        )
    return (
        "Call context: the caller's number is not registered with the bank. You can help with "
        "products and connect a colleague; personal details and card actions are not possible "
        "on this call."
    )
