"""Authentication levels. See docs/design/control-layer.md, "Authentication"."""

from enum import IntEnum, StrEnum


class AuthLevel(IntEnum):
    """How sure the control layer is about who is calling. Higher unlocks more."""

    L0_ANONYMOUS = 0  # any call: products, rates, transfer
    L1_RECOGNISED = 1  # call from a registered mobile; unlocks nothing personal
    L2_VERIFIED = 2  # L1 + one knowledge factor: data, protective actions
    L3_STEP_UP = 3  # L2 + keypad one-time code: risk-increasing actions


class VerificationFactor(StrEnum):
    DATE_OF_BIRTH = "dob"
    DEBIT_CARD_LAST4 = "debit_last4"
    CREDIT_CARD_LAST4 = "credit_last4"
    ONE_TIME_CODE = "otp"  # step-up only, keypad only


class CaptureMethod(StrEnum):
    KEYPAD = "keypad"
    SPOKEN = "spoken"


MAX_VERIFICATION_ATTEMPTS = 3
LOCKOUT_MINUTES = 30
