"""Machine translation of server-written sentences into a preview language (decision 85).

The bank writes its sentences (outcomes, verification prompts, answers) in English or Hindi.
For a preview language they go through Sarvam's translate API before they are spoken. Kept in
English, never translated:
- read-backs: the caller agrees to exactly what the bank wrote (the agent code skips them);
- any sentence with keypad instructions ("press 1 for yes and 2 for no"). Measured 15 Dec: one
  Punjabi translation said "press 1" for no, which would turn a "no" into a confirmation.
The English sentence is also used when:
- the translation fails or takes longer than the timeout, or
- the translation lost or changed a figure: every digit run and every reference
  (AU-20261215-0042) must come through unchanged (measured 15 Dec: a Tamil read-back lost the
  card ending).

Translations are cached per call (fillers and repeated read-backs are translated once). The
text is never logged. Measured 15 Dec: about 1.2 s per sentence (sarvam-translate:v1).
"""

import asyncio
import re
from collections import Counter
from typing import TYPE_CHECKING

import httpx
from loguru import logger

from aus_agent.language import ReplyLanguage, is_preview
from aus_agent.safety.numbers import ascii_digits

if TYPE_CHECKING:
    from aus_agent.config import AgentSettings

SARVAM_TRANSLATE_URL = "https://api.sarvam.ai/translate"
DEFAULT_MODEL = "sarvam-translate:v1"
_RUN = re.compile(r"\d+(?:[.,]\d+)*")
_REFERENCE = re.compile(r"\bAU-[A-Z0-9-]+", re.I)
_SENTENCE = re.compile(r"(?<=[.!?।])\s+")
_KEYPAD = re.compile(r"\b(?:press|enter|keypad|dial|type)\b|#", re.I)
# "card ending 4 7 6 1" came back as "card whose end date is ..." in Marathi, Bengali and
# Gujarati (15 Dec): the digits survive, so the figure check passes, but the meaning is lost.
# Said plainly before translating, it reads as the last digits.
_ENDING = re.compile(r"\bending(?:\s+in)?(?=\s+\d)", re.I)


def for_translation(text: str) -> str:
    """The English sentence reworded where a literal translation goes wrong."""
    return _ENDING.sub("with last digits", text)


def keeps_figures(source: str, translated: str) -> bool:
    """True when the translation has the same figures and references as the source.

    Digit runs are compared as a multiset (word order changes between languages); a card ending
    said digit by digit ("4 7 6 1") may come back joined, so the digits in order also count."""
    src, out = ascii_digits(source), ascii_digits(translated)
    if Counter(m.upper() for m in _REFERENCE.findall(src)) != Counter(
        m.upper() for m in _REFERENCE.findall(out)
    ):
        return False
    if Counter(_RUN.findall(src)) == Counter(_RUN.findall(out)):
        return True
    return re.sub(r"\D", "", src) == re.sub(r"\D", "", out)


async def _same(text: str) -> str:
    return text


class Translator:
    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_MODEL,
        timeout: float = 2.5,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key, self.model, self.timeout = api_key, model, timeout
        self._client = client
        self._owns_client = client is None
        self._cache: dict[tuple[ReplyLanguage, str], str] = {}
        self.fallbacks = 0  # sentences spoken in English because translation failed

    def cached(self, text: str, lang: ReplyLanguage) -> str | None:
        return self._cache.get((lang, text))

    async def to(self, text: str, lang: ReplyLanguage) -> str:
        """The text in the given preview language. Keypad sentences stay in English; any part
        that cannot be translated safely stays as it was."""
        if not is_preview(lang) or not text.strip() or not self.api_key:
            return text
        runs: list[tuple[bool, list[str]]] = []  # (keep in English, sentences)
        for sentence in _SENTENCE.split(text.strip()):
            keep = bool(_KEYPAD.search(sentence))
            if runs and runs[-1][0] == keep:
                runs[-1][1].append(sentence)
            else:
                runs.append((keep, [sentence]))
        parts = await asyncio.gather(
            *(_same(" ".join(r)) if keep else self._one(" ".join(r), lang) for keep, r in runs)
        )
        return " ".join(parts)

    async def _one(self, text: str, lang: ReplyLanguage) -> str:
        if (hit := self._cache.get((lang, text))) is not None:
            return hit
        source = for_translation(text)
        try:
            out = await asyncio.wait_for(self._request(source, lang), self.timeout)
        except Exception as exc:  # timeout, network, HTTP error: speak the original
            self.fallbacks += 1
            logger.warning(f"translation to {lang.value} failed ({type(exc).__name__}); English")
            return text
        out = ascii_digits(out or "").strip()
        if not out or not keeps_figures(source, out):
            self.fallbacks += 1
            logger.warning(f"translation to {lang.value} changed a figure; English used")
            return text
        self._cache[(lang, text)] = out
        return out

    async def _request(self, text: str, lang: ReplyLanguage) -> str:
        body = {
            "input": text,
            "source_language_code": "en-IN",
            "target_language_code": lang.value,
            "model": self.model,
        }
        headers = {"API-Subscription-Key": self.api_key}
        if self._client is None:  # one connection per call: no TLS handshake per sentence
            self._client = httpx.AsyncClient(timeout=self.timeout)
        resp = await self._client.post(SARVAM_TRANSLATE_URL, json=body, headers=headers)
        resp.raise_for_status()
        return resp.json().get("translated_text", "")

    async def close(self) -> None:
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None

    async def warm(self, texts: list[str], lang: ReplyLanguage) -> None:
        """Translate short fixed sentences (fillers, fallbacks) ahead of need."""
        await asyncio.gather(*(self.to(t, lang) for t in texts), return_exceptions=True)


def translator_for(settings: "AgentSettings") -> Translator:
    return Translator(
        settings.sarvam_api_key.get_secret_value(), model=settings.sarvam_translate_model
    )
