"""Synthetic data for AU Saathi. Everything produced here is SIMULATED. Phase 2.

spec.py     the shape the brief describes: counts, sheets, columns
bank.py     100 customers, accounts, deposits, loans, cards, 1,742 transactions
workbook.py writes data/raw/mock_au_core_banking.xlsx
loader.py   loads the workbook into PostgreSQL (encrypting and hashing PII)
cli.py      `uv run aus-mockdata generate|load`
"""

SEED = 20261211
