"""Redaction of caller input, before the LLM, the transcript or any log sees it.

- An OTP, PIN, CVV or password said aloud: the digits become [redacted].
- Digits in any Indian script are read as 0-9 first, so these rules hold in every language.
- Any run of 9 or more digits, even spoken in groups ("4321 0987 6543 2109"): kept as
  "number ending 2109", so the agent can still tell which product is meant.
"""

import re
from dataclasses import dataclass, field

from aus_agent.safety.numbers import ascii_digits

SECRET_WORDS = (
    r"otp|o\.t\.p|one[- ]time (?:code|password)|pin|m-?pin|upi pin|cvv|cvc|password|passcode"
    r"|ओटीपी|पिन|पासवर्ड|सीवीवी"
    # 'OTP' written in the preview languages' scripts (Gurmukhi, Gujarati, Bengali, Tamil,
    # Telugu, Kannada). Marathi uses the Devanagari forms above.
    r"|ਓਟੀਪੀ|ઓટીપી|ওটিপি|ஓடிபி|ఓటీపీ|ఓటిపి|ಒಟಿಪಿ|ಓಟಿಪಿ"
)
# A secret word followed (within a few words) by a digit sequence of 3 to 8 digits.
# Lookarounds instead of \b: word boundaries are unreliable next to Devanagari vowel signs.
SECRET_WORD = rf"(?<![A-Za-z])(?:{SECRET_WORDS})(?![A-Za-z])"
_SECRET = re.compile(
    rf"(?P<word>{SECRET_WORD})(?P<gap>[^\d]{{0,25}}?)(?P<digits>\d(?:[\s-]?\d){{2,7}})",
    re.IGNORECASE,
)
# Digit groups that together make 9+ digits: card and account numbers.
_LONG = re.compile(r"\d(?:[\s-]?\d){8,}")


@dataclass
class Redaction:
    text: str
    secrets: int = 0
    long_numbers: int = 0
    kinds: list[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return bool(self.secrets or self.long_numbers)


def redact(text: str) -> Redaction:
    out = ascii_digits(text)
    result = Redaction(text=out)

    def secret(m: re.Match) -> str:
        result.secrets += 1
        result.kinds.append(m.group("word").lower())
        return f"{m.group('word')}{m.group('gap')}[redacted]"

    out = _SECRET.sub(secret, out)

    def long_number(m: re.Match) -> str:
        digits = re.sub(r"\D", "", m.group())
        result.long_numbers += 1
        return f"[number ending {digits[-4:]}]"

    out = _LONG.sub(long_number, out)
    result.text = out
    return result
