"""The data shape the brief describes. Generators and tests both read these numbers.

Open point for Phase 2: the brief's figures do not fit together. 100 customers with up to
three accounts and the last five transactions each allow at most 1,500 rows, yet the brief
says 1,742. Phase 2 decides how to reconcile this (for example, credit card transactions in
the same sheet) and records the choice in docs/plan/decisions.md.
"""

CUSTOMERS = 100
TRANSACTIONS = 1742
MAX_ACCOUNTS_PER_CUSTOMER = 3
MAX_TRANSACTIONS_PER_ACCOUNT = 5

WORKBOOK_NAME = "mock_au_core_banking.xlsx"
SHEETS = ("Customer_Master", "Last_5_Transactions", "Card_Mapping", "Data_Dictionary")
