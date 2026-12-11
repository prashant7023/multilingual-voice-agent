from datetime import date

import pytest
from cryptography.fernet import Fernet

from aus_bank.security.pii import InvalidMobile, PiiKeys, normalise_mobile

KEYS = PiiKeys(hash_key=b"test-hash-key", fernet_key=Fernet.generate_key())


@pytest.mark.parametrize(
    "raw", ["9829012345", "+91 98290 12345", "919829012345", "09829012345", "98290-12345"]
)
def test_mobile_formats_normalise_to_ten_digits(raw):
    assert normalise_mobile(raw) == "9829012345"


@pytest.mark.parametrize("raw", ["", "12345", "1829012345", "+1 415 555 0100"])
def test_invalid_mobiles_are_rejected(raw):
    with pytest.raises(InvalidMobile):
        normalise_mobile(raw)


def test_same_number_in_any_format_hashes_the_same():
    assert KEYS.mobile_hash("+91 98290 12345") == KEYS.mobile_hash("09829012345")


def test_hash_namespaces_do_not_collide():
    assert KEYS.keyed_hash("mobile", "1987-04-23") != KEYS.keyed_hash("dob", "1987-04-23")


def test_dob_accepts_date_or_iso_string():
    assert KEYS.dob_hash(date(1987, 4, 23)) == KEYS.dob_hash("1987-04-23")


def test_encryption_round_trips_and_is_not_plain():
    token = KEYS.encrypt("9829012345")
    assert b"9829012345" not in token
    assert KEYS.decrypt(token) == "9829012345"
