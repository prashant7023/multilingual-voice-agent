# Mock AU Core Banking (SIMULATED)

The data service behind the control layer. It holds synthetic customers only, and it labels itself as simulated in every response, in the console and in the README.

**We generate the data ourselves.** The organisers do not supply it, so `tools/mockdata` produces an Excel workbook (`data/raw/mock_au_core_banking.xlsx`) shaped as the brief describes, with a fixed seed so every run is identical. The loader reads that workbook, which keeps the path open for a real file later. Snapshot date: 10 December 2026.

## Source data (generated)

| Sheet | Rows | Contents |
| --- | --- | --- |
| `About` | — | Simulated-data notice, snapshot date, counts |
| `Customer_Master` | 100 | Name, mobile number, CIF ID, date of birth, up to three savings accounts (number, type, balance), fixed deposit (number, principal, rate, start and maturity dates), loan (number, type, balance, EMI, EMIs paid and left, due date), debit card (last 4, e-commerce / POS / ATM status), credit card (last 4, type, card account number, outstanding, limit, due date, bill date) |
| `Last_5_Transactions` | 1,742 | Account number, date, description, credit or debit, amount. Up to five per savings account, fixed deposit, loan and credit card (decision 45) |
| `Card_Mapping` | 6 | BSBDA and Vikaas → RuPay Classic; Digital → RuPay Platinum; Value → Visa Gold; Platinum → Platinum Debit Card; Royale → Royale Debit Card |
| `Data_Dictionary` | — | Meaning of every field; fields beyond the brief's list are marked "added" |

As loaded on 11 December: 202 savings accounts, 68 fixed deposits, 57 loans, 100 debit cards, 62 credit cards. CIF0000001 to CIF0000003 hold every product and are the demo customers.

## Tables

Bank data, loaded once from the Excel file:

| Table | Key columns | Notes |
| --- | --- | --- |
| `customers` | `cif_id`, `name`, `mobile_enc`, `mobile_hash`, `dob_enc` | Mobile and date of birth encrypted; a keyed hash allows lookup by caller number |
| `accounts` | `account_no`, `cif_id`, `type`, `balance` | The three account slots become rows |
| `fixed_deposits` | `cif_id`, `balance`, `rate`, `maturity_date` | — |
| `loans` | `cif_id`, `outstanding`, `emi`, `emis_paid`, `emis_left`, `due_date` | — |
| `debit_cards` | `card_id`, `cif_id`, `account_no`, `last4`, `card_type`, `ecom_on`, `pos_on`, `atm_on`, `status` | `card_type` from the mapping; `status` is ours (see below) |
| `credit_cards` | `card_id`, `cif_id`, `last4`, `card_type`, `outstanding`, `credit_limit`, `due_date`, `bill_date`, `status` | — |
| `transactions` | `account_no`, `txn_date`, `description`, `cr_dr`, `amount`, `cif_id`, `product` | Up to five per product; `cif_id` lets every query filter by the session's customer |

Runtime tables, written by the control layer:

| Table | Purpose |
| --- | --- |
| `sessions` | One per call: call ID, customer if recognised, auth level, failed attempts, expiry |
| `pending_actions` | Prepared actions awaiting confirmation: action, card, read-back text, expiry, used flag |
| `otp_challenges` | Simulated one-time codes: hashed code, expiry, attempts |
| `demo_bindings` | Phone number → synthetic customer, time-limited, for judges' phones |
| `customer_prefs` | Preferred language |
| `notifications` | Simulated SMS messages (confirmations, one-time codes) shown in the console |
| `interactions`, `audit_events` | See [control-layer.md](control-layer.md) |
| `handoffs` | Transfer context packets for the agent desk |
| `callbacks` | Callback requests when a desk is closed |

## What we add beyond the brief's fields

These are labelled "added" in the data dictionary and listed in the README.

| Addition | Why | How it is generated |
| --- | --- | --- |
| Date of birth | A second verification factor that does not depend on having the card | Age 21 to 76, fixed seed |
| FD start date, account numbers for FDs, loans and card accounts, loan type | Lets the maturity amount use the real term, and lets transactions cover every product | Fixed seed; FD rate taken from the rates sheet for the tenure and age |
| Card `status` (`active`, `temp_blocked`, `perm_blocked`) | The data has channel switches but no block state | All cards start `active` |
| One-time code | Step-up for risk-increasing actions | Random six digits, shown in the console as a simulated SMS |
| Fixed deposit maturity amount | The brief's own example asks "how much will I receive from it?" | Formula below |
| Derived totals | The LLM must not do arithmetic | Computed by the server on request |

### Derived values

| Value | Formula | Caveat spoken |
| --- | --- | --- |
| FD maturity amount | `principal × (1 + rate/400)^(4 × (maturity − start)/365)`, quarterly compounding over the deposit's term | "Yeh ek anumaan hai." |
| Days to maturity | `maturity_date − today` | — |
| Available credit limit | `credit_limit − outstanding` | — |
| Loan months remaining | `emis_left` | — |
| Total savings balance | Sum across the customer's accounts | Only when the caller asks for a total |

"FD balance" in our data is the principal (decision 48).

## Service endpoints

The control layer exposes one endpoint per tool to the agent service, authenticated with a per-call service credential. The bank module underneath is internal only.

| Tool | Returns | Clarifies when |
| --- | --- | --- |
| `get_account_balance(account_hint?)` | Type, last 4, balance | The customer has more than one account and no hint matches |
| `get_fixed_deposit()` | Balance, rate, maturity date, days left, estimated maturity amount | — |
| `get_loan_details()` | Outstanding, EMI, EMIs paid and left, next due date | — |
| `get_credit_card()` | Type, last 4, outstanding, limit, available limit, due date, bill date | — |
| `get_debit_card_status(card_hint?)` | Type, last 4, block status, the three channel switches | More than one card |
| `get_recent_transactions(account_hint?, count≤5)` | Date, description, credit or debit, amount | More than one account |
| `get_relationship_summary()` | Products held, with one headline figure each | — |
| `prepare_card_action(card_hint, action, channel?)` | Pending ID and the read-back sentence | The card is ambiguous |
| `confirm_card_action(pending_id)` | Outcome sentence, new state, reference number | — |
| `start_verification()`, `submit_verification(factor, value)`, `request_step_up()` | Next instruction, or generic pass or fail | — |
| `transfer_to_human(department, reason_code, summary)` | Queue status and a reference | — |
| `get_rate(...)`, `search_knowledge(...)` | See [knowledge-base.md](knowledge-base.md) | — |

Design rules:

- **Hints, not identifiers.** The LLM passes what the caller said ("Royale wala", "4821"). The server resolves it against the customer's own products or asks for clarification.
- **Narrow responses.** Each tool returns only its own fields. There is no "get customer" call.
- **Idempotent actions.** `confirm_card_action` can be retried safely; a second call returns the first result.
- **State checks.** Blocking an already blocked card, or switching on a channel that is already on, returns a clear "already done" result instead of an error.
- **Permanent block is final.** A permanently blocked card cannot be unblocked; the outcome sentence says a replacement card is needed and offers a transfer.

## Fault injection

A switch on the bank module, settable from the console and the eval harness, makes chosen calls slow, fail or time out. It exists to test and demonstrate the brief's "unavailable services" behaviour, and to prove that a failed action is never announced as done.

## Reset

`scripts/reset_bank` reloads the Excel data and clears runtime tables. Evals call it before each run so results are reproducible, and the demo calls it before going on stage.
