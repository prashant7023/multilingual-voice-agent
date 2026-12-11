"""Department -> desk phone number. Numbers come from settings (team members' phones)."""

from aus_bank.config import BankSettings
from aus_shared.banking import Department


def desk_number(settings: BankSettings, department: Department) -> str | None:
    """Every department falls back to the general desk until it has its own number."""
    specific = {
        Department.CARDS_AND_FRAUD: settings.desk_cards_number,
    }.get(department)
    return specific or settings.desk_general_number or None
