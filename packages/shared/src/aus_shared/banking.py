"""Banking vocabulary shared by the mock bank, the control layer, the agent and the evals."""

from enum import StrEnum


class AccountType(StrEnum):
    BSBDA = "BSBDA"
    VIKAAS = "Vikaas"
    DIGITAL = "Digital"
    VALUE = "Value"
    PLATINUM = "Platinum"
    ROYALE = "Royale"


class DebitCardType(StrEnum):
    RUPAY_CLASSIC = "RuPay Classic"
    RUPAY_PLATINUM = "RuPay Platinum"
    VISA_GOLD = "Visa Gold"
    PLATINUM_DEBIT = "Platinum Debit Card"
    ROYALE_DEBIT = "Royale Debit Card"


# From the brief: account type decides the debit card type.
ACCOUNT_TO_DEBIT_CARD: dict[AccountType, DebitCardType] = {
    AccountType.BSBDA: DebitCardType.RUPAY_CLASSIC,
    AccountType.VIKAAS: DebitCardType.RUPAY_CLASSIC,
    AccountType.DIGITAL: DebitCardType.RUPAY_PLATINUM,
    AccountType.VALUE: DebitCardType.VISA_GOLD,
    AccountType.PLATINUM: DebitCardType.PLATINUM_DEBIT,
    AccountType.ROYALE: DebitCardType.ROYALE_DEBIT,
}


class CardKind(StrEnum):
    DEBIT = "debit"
    CREDIT = "credit"


class CardStatus(StrEnum):
    ACTIVE = "active"
    TEMP_BLOCKED = "temp_blocked"
    PERM_BLOCKED = "perm_blocked"


class CardChannel(StrEnum):
    ECOM = "ecom"
    POS = "pos"
    ATM = "atm"


class CardAction(StrEnum):
    BLOCK_TEMPORARY = "block_temporary"
    BLOCK_PERMANENT = "block_permanent"
    UNBLOCK = "unblock"
    CHANNEL_OFF = "channel_off"
    CHANNEL_ON = "channel_on"

    @property
    def is_protective(self) -> bool:
        """Protective actions reduce risk and are allowed at L2."""
        return self in {
            CardAction.BLOCK_TEMPORARY,
            CardAction.BLOCK_PERMANENT,
            CardAction.CHANNEL_OFF,
        }

    @property
    def needs_channel(self) -> bool:
        return self in {CardAction.CHANNEL_OFF, CardAction.CHANNEL_ON}


class Department(StrEnum):
    CARDS_AND_FRAUD = "cards_and_fraud"
    GRIEVANCE = "grievance"
    LOANS = "loans"
    WEALTH = "wealth"
    ACCOUNTS = "accounts"
    GENERAL = "general"


class TransferReason(StrEnum):
    EXPLICIT_REQUEST = "explicit_request"
    FRAUD_REPORTED = "fraud_reported"
    COMPLAINT = "complaint"
    OUT_OF_SCOPE = "out_of_scope"
    ADVICE_REQUESTED = "advice_requested"
    VERIFICATION_LOCKED = "verification_locked"
    REPAIR_LOOP = "repair_loop_exceeded"
    SYSTEM_FAILURE = "system_failure"
