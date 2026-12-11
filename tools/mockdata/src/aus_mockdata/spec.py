"""The data shape the brief describes. Generators and tests both read these numbers.

The brief's figures do not fit savings accounts alone: 100 customers with up to three accounts
and the last five transactions each allow at most 1,500 rows, yet it says 1,742. The transaction
sheet is keyed by account number, and fixed deposits, loans and credit cards have account numbers
too, so the sheet holds the last five transactions of every product (decision 45).
"""

from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
DATA_RAW = REPO_ROOT / "data" / "raw"
KB_SOURCE = REPO_ROOT / "kb" / "source"
KB_BUILT = REPO_ROOT / "kb" / "built"

SEED = 20261211
AS_OF = date(2026, 12, 10)  # the data is a snapshot taken on this day

CUSTOMERS = 100
TRANSACTIONS = 1742
MAX_ACCOUNTS_PER_CUSTOMER = 3
MAX_TRANSACTIONS_PER_ACCOUNT = 5

# The first three customers hold every product, so demos and docs can rely on them.
DEMO_CUSTOMERS = {"CIF0000001": 2, "CIF0000002": 3, "CIF0000003": 2}  # CIF -> savings accounts

WORKBOOK_NAME = "mock_au_core_banking.xlsx"
SHEETS = ("About", "Customer_Master", "Last_5_Transactions", "Card_Mapping", "Data_Dictionary")
SIMULATED_NOTICE = (
    "SIMULATED DATA. Every name, number and balance in this workbook is invented for the AUreka "
    "hackathon prototype. It does not describe any real person or any real AU Small Finance Bank "
    "customer, account or product term."
)
