# Phase 2: Mock data and knowledge base

Completed 11 December 2026. The organisers supply no data, so this phase builds all of it: a synthetic bank shaped like the brief's Excel, loaded into Supabase, and an illustrative knowledge base built into the form the agent will use. Everything is labelled SIMULATED.

## Result

| Check | Result |
| --- | --- |
| Customers and transactions | 100 and 1,742, exactly as the brief states |
| Loaded into Supabase | 100 customers, 202 savings accounts, 68 fixed deposits, 57 loans, 100 debit cards, 62 credit cards, 1,742 transactions |
| Deterministic | Same seed gives identical data on every run |
| Ownership | 0 transactions whose account belongs to a different customer |
| Personal data | Mobile numbers and dates of birth stored encrypted; lookup by keyed hash works for any phone-number format |
| Least privilege | The service's role can read bank data but cannot insert customers or change balances |
| Knowledge base | 69 rate rows, 57 passages, 28 products, 35 glossary terms; about 6,300 tokens |
| Lint and tests | Clean; 88 tests pass, 3 of them against Supabase |

## What was built

| Area | Location | Contents |
| --- | --- | --- |
| Generator | `tools/mockdata/src/aus_mockdata/bank.py` | Customers, accounts, deposits, loans, cards and transactions with realistic Indian names, balances by account type, consistent EMIs and FD rates from the rates sheet |
| Workbook | `data/raw/mock_au_core_banking.xlsx` | Sheets About, Customer_Master, Last_5_Transactions, Card_Mapping, Data_Dictionary |
| Loader | `tools/mockdata/src/aus_mockdata/loader.py` | Reads the workbook, encrypts and hashes personal data, replaces bank and control data in one transaction |
| PII protection | `services/bank/src/aus_bank/security/pii.py` | Mobile normalisation, keyed hashes, Fernet encryption; shared by the loader and the control layer |
| Migration 0005 | `services/bank/src/aus_bank/db/sql/005_transactions_all_products.sql` | Transactions across all products, with owner and product columns |
| Knowledge base | `kb/source/` → `kb/built/` | Three documents, rates CSV, products, glossary; builder with validation |
| Tasks | `pyproject.toml` | `poe data`, `data-generate`, `data-load`, `kb-build` |

## Decisions made in this phase

Recorded in [decisions.md](../plan/decisions.md):

- **45:** transactions span savings, deposits, loans and cards, which resolves the brief's 1,742 figure.
- **46:** the whole knowledge base goes in the cached prompt; no retrieval or vector database.
- **47:** the rates CSV is the single source for every figure.
- **48:** generated data includes an FD start date, so maturity amounts use the real term.
- **49:** migrations set role passwords only for new roles.

## Findings

- **The brief's numbers conflict.** 1,742 transactions cannot fit 100 customers × 3 savings accounts × 5. Spreading them across every product fits, and gives richer history.
- **Re-setting a database password breaks pooled logins for a few minutes,** even when the password is unchanged. Fixed in the migration runner.
- **The knowledge base is small** (about 6,300 tokens), which removes the retrieval decision entirely.

## Demo customers

CIF0000001 to CIF0000003 hold every product. CIF0000001 has two savings accounts (Digital and Vikaas), a fixed deposit at 7.75%, a two-wheeler loan with 2 EMIs left, and an ixigo AU credit card. Use these for scripted journeys.

## How to run

```bash
python -m uv run poe data          # generate, build the knowledge base, load into Supabase
python -m uv run poe test-db       # includes the load test
```

## Not done in this phase (by design)

The tools that read this data (balances, deposits, cards, rates) are Phase 3. Test recordings are made in Phase 7.
