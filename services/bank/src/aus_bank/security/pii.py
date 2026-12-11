"""Personal data at rest: keyed hashes for lookup and comparison, encryption for storage.

- Mobile numbers and dates of birth are stored encrypted (Fernet, AES-128-CBC + HMAC).
- Lookups and verification compare keyed hashes (HMAC-SHA256), so a match never needs the
  plain value, and a leaked hash cannot be reversed without the key.
- Used by the data loader (tools/mockdata) and the control layer, so both agree exactly.
"""

import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import date

from cryptography.fernet import Fernet

_DIGITS = re.compile(r"\D")


class InvalidMobile(ValueError):
    pass


def normalise_mobile(raw: str) -> str:
    """Any Indian format -> the 10-digit national number.

    '+91 98290 12345', '919829012345', '09829012345' -> '9829012345'
    """
    digits = _DIGITS.sub("", raw or "")
    if len(digits) > 10 and digits.startswith(("91", "0")):
        digits = digits[-10:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise InvalidMobile("not a 10-digit Indian mobile number")
    return digits


def normalise_dob(value: date | str) -> str:
    """Canonical form for hashing: ISO date, e.g. '1987-04-23'."""
    return value.isoformat() if isinstance(value, date) else date.fromisoformat(value).isoformat()


@dataclass(frozen=True)
class PiiKeys:
    hash_key: bytes
    fernet_key: bytes

    @classmethod
    def from_settings(cls, settings) -> "PiiKeys":
        hash_key = settings.pii_hash_key.get_secret_value().encode()
        fernet_key = settings.pii_encryption_key.get_secret_value().encode()
        if not hash_key or not fernet_key:
            raise RuntimeError("PII_HASH_KEY and PII_ENCRYPTION_KEY must be set in .env")
        return cls(hash_key, fernet_key)

    def keyed_hash(self, kind: str, value: str) -> bytes:
        """`kind` separates namespaces so a mobile hash can never match a DOB hash."""
        return hmac.new(self.hash_key, f"{kind}:{value}".encode(), hashlib.sha256).digest()

    def mobile_hash(self, raw: str) -> bytes:
        return self.keyed_hash("mobile", normalise_mobile(raw))

    def dob_hash(self, value: date | str) -> bytes:
        return self.keyed_hash("dob", normalise_dob(value))

    def encrypt(self, value: str) -> bytes:
        return Fernet(self.fernet_key).encrypt(value.encode())

    def decrypt(self, token: bytes) -> str:
        return Fernet(self.fernet_key).decrypt(token).decode()
