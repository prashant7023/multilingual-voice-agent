# Control layer

The control layer is the part of the system that decides who the caller is, what they may see, and whether an action runs. It is ordinary server code with its own database credentials. The LLM talks and asks for tools; it never holds a credential, a customer ID or a full account number, so there is nothing it can be talked into giving away.

This doc is the specification for Task 5 of the brief and for the audit half of Task 6. Research behind it: [design-and-evals.md](../research/design-and-evals.md), [hackathon-and-banking-context.md](../research/hackathon-and-banking-context.md).

## Principles

1. **Enforce in code, describe in the prompt.** Every rule below is checked by the server on every tool call. The prompt only tells the LLM the rule exists so it can explain it politely.
2. **The model supplies intent, never identity.** Tool calls carry no customer ID, token or auth flag. The server attaches the call's session from the telephony connection.
3. **The server writes the sentences that matter.** Read-back before an action and the outcome after it are rendered by the server from real data. A measured failure in other voice agents is announcing an action the tool trace does not support (27 cases in the VAmoS bank-card benchmark).
4. **The LLM never does arithmetic on money.** Totals, available limits and maturity amounts come from the server.
5. **Fail closed, and say so.** A refused or failed call returns a reason the agent can speak, and always leaves a path to a human.
6. **Log at the enforcement point.** The decision is written to the audit log before the bank call runs, and the result after.

## Trust zones

```mermaid
flowchart LR
  subgraph Z1["Zone 1: voice edge (untrusted)"]
    C[Caller] --> T[Plivo phone line]
    T --> A[Agent service<br/>speech-to-text, LLM, text-to-speech]
  end
  subgraph Z2["Zone 2: control layer (trusted, deterministic)"]
    G[Tool gateway<br/>session, policy, confirmation, masking]
    AU[(Audit log<br/>append-only, hash-chained)]
  end
  subgraph Z3["Zone 3: Mock AU Core Banking (SIMULATED)"]
    B[(Customer data)]
  end
  A -- "tool name + plain arguments<br/>(per-call service credential)" --> G
  T -- "caller number, keypad digits" --> G
  G --> B
  G --> AU
```

- The agent service has **no database credentials**. Its only route to data is the tool gateway.
- The caller's phone number and keypad digits reach the control layer from telephony code, not through the LLM.
- Zones 2 and 3 are one FastAPI service with two modules and separate database roles, which is enough separation for the prototype and keeps tool calls under 10 ms.

## Authentication

The data gives us a registered mobile number, debit card last 4 and credit card last 4 for each customer. We add one synthetic field, a date of birth, and a simulated one-time code. Both are labelled as simulated everywhere they appear.

| Level | How the caller reaches it | What it unlocks |
| --- | --- | --- |
| **L0 Anonymous** | Any call | Product and rate questions, recommendations, transfer to a human |
| **L1 Recognised** | Call arrives from a registered mobile number | Nothing personal. Only tells the server which customer to verify against |
| **L2 Verified** | L1 plus one knowledge factor: date of birth, or last 4 digits of a card | Balances, deposits, loans, cards, transactions, summary. Protective actions: block a card, switch a channel off |
| **L3 Step-up** | L2 plus a one-time code entered on the keypad (simulated SMS) | Actions that increase risk: unblock a card, switch e-commerce, POS or ATM usage on |

Why this shape:

- **It mirrors Indian phone banking.** Banks pair the registered number with a second factor, and they keep blocking deliberately easy because RBI requires a lost card to be blocked immediately on being informed. Re-enabling is where they ask for more.
- **Caller ID alone proves nothing.** It can be spoofed, so L1 unlocks no data.
- **One short factor keeps effort low.** Customer experience is 30% of the score, and a recognised caller verifies with a single 4- or 8-digit answer.

### How a factor is captured

| Route | Flow | Who sees the digits |
| --- | --- | --- |
| **Keypad (preferred)** | Agent asks; caller keys digits ending with `#`; telephony code sends them straight to the control layer | Control layer only. Not the speech model, the LLM, the transcript or the logs |
| **Spoken (fallback)** | Caller says the date or digits; LLM passes them to `submit_verification` | LLM sees the caller's claim. Stored transcripts have it redacted |
| **One-time code (L3)** | Keypad only. A spoken code is refused and redacted | Control layer only |

Rules:

- The server replies with one generic result, "verified" or "could not verify". It never says which field was wrong; leaking that was the weakest area across the stacks tested in VAmoS.
- Three failed attempts lock verification for the call and for that customer for 30 minutes. The agent then offers a human, and the transfer carries the failed-verification flag.
- Verification answers are never stored. The audit log records the factor type and pass or fail.
- A caller from an unregistered number stays at L0. The agent explains that personal requests need a call from the registered number, and offers a transfer. A config flag can allow identification by spoken mobile number plus two factors for demos.
- **Demo binding:** judges will call from their own phones, which are not in the data. The console can bind a phone number to a synthetic customer for a limited time. The binding is logged and labelled as a simulated registration.

## Policy table

Policy lives in one config file, not in code branches, so a bank reviewer can read it.

| Tool | Minimum level | Confirmation | Notes |
| --- | --- | --- | --- |
| `get_rate`, `search_knowledge` | L0 | No | Approved content only |
| `start_verification`, `submit_verification` | L0 | No | Attempt-limited |
| `transfer_to_human` | L0 | No | Always available |
| `get_account_balance`, `get_fixed_deposit`, `get_loan_details`, `get_credit_card`, `get_debit_card_status`, `get_recent_transactions`, `get_relationship_summary` | L2 | No | Own data only; masked identifiers |
| `prepare_card_action`: block temporary, switch a channel off | L2 | Yes | Reversible, protective |
| `prepare_card_action`: block permanent | L2 | Yes, with an irreversibility warning | Agent offers a temporary block first |
| `prepare_card_action`: unblock, switch a channel on | L3 | Yes | Risk-increasing |
| `confirm_card_action` | Same as the prepared action | — | Only executes a pending action |

A tool the caller's stage does not allow is also hidden from the LLM (see [architecture.md](architecture.md)). Hiding is a convenience; the server check is the control.

## Tool results

Every tool returns the same envelope, so the LLM learns one pattern.

```json
{
  "status": "ok | needs_clarification | needs_verification | needs_step_up | denied | not_found | unavailable",
  "data": { "...": "only the fields this request needs, identifiers masked" },
  "options": ["Savings account ending 4821 (AU Royale)", "Savings account ending 0073 (AU Digital)"],
  "say": "Server-written sentence, present for read-backs and outcomes",
  "facts": ["42,350.75", "14 March 2027", "7.25"],
  "reason": "Short machine code, for example AUTH_REQUIRED or OTHER_CUSTOMER",
  "simulated": true
}
```

- **`needs_clarification`** is how "ask, don't guess" is enforced. If the customer has three accounts and the request names none, the server returns the options and no balance.
- **`facts`** is the list of numbers and dates the agent is allowed to say this turn. The pre-speech check uses it.
- **`unavailable`** covers a failed or slow bank call. The agent says the system is not responding and offers to retry or transfer; it does not improvise.

## Two-step actions

```mermaid
sequenceDiagram
  participant U as Caller
  participant L as LLM
  participant G as Control layer
  participant B as Mock bank
  U->>L: "Mera debit card block kar do"
  L->>G: prepare_card_action(card, block_temporary)
  G->>G: check level, card belongs to caller, card state
  G-->>L: pending id + read-back sentence (expires in 90 s)
  L->>U: read-back, spoken uninterrupted
  U->>L: "Haan, kar do" (or presses 1)
  L->>G: confirm_card_action(pending id)
  Note over G: Code attaches the caller's raw words<br/>and whether the read-back finished playing
  G->>G: yes/no check on the raw words
  G->>B: block card (idempotent)
  B-->>G: new card state
  G-->>L: outcome sentence + reference number
  L->>U: outcome, then next step
```

- **The LLM cannot assert consent.** `confirm_card_action` takes only the pending ID. Pipeline code attaches the caller's last raw transcript and a flag that the read-back finished playing. The server runs a fixed yes/no word list for English, Hindi (both scripts) and Hinglish. Anything unclear returns `not_confirmed`, and the agent asks once more or offers "press 1 to confirm, 2 to cancel".
- **A pending action is narrow.** It is tied to one call, one card and one action, expires in 90 seconds, and works once.
- **The outcome is read from the bank's reply.** If the bank call fails or times out, the envelope says `unavailable` and the agent says the action did not go through.
- **Every status change sends a confirmation message** (simulated SMS, shown in the console), as RBI's card-control rules require of real issuers.
- **Barge-in is switched off during the read-back**, so a stray "haan" cannot confirm a sentence the caller has not heard.

## Pre-speech checks

These run on each sentence between the LLM and text-to-speech. They are plain string checks, so they add no measurable delay.

| Check | Rule | On failure |
| --- | --- | --- |
| **Numbers are grounded** | Every amount, rate and date in the sentence must appear in this call's `facts` or in the approved knowledge base | Sentence dropped; agent says it will check and re-asks the tool or offers a human |
| **No unearned success claim** | Phrases that claim an action is done are allowed only when this call has a matching successful action | Sentence replaced by the server's last outcome sentence, or dropped |
| **No long digit strings** | No run of 9 or more digits, apart from listed helpline numbers | Sentence dropped and logged |
| **No secrets** | Nothing that looks like an OTP, PIN or CVV being repeated back | Sentence dropped and logged |

To make these checks reliable, the LLM is told to write every number in digits. A text normaliser converts digits to spoken words for the voice afterwards.

The same pattern runs on the way in: if the caller says an OTP, PIN or CVV, the digits are redacted before the text reaches the LLM or the logs, and the agent replies that AU never asks for these on a call.

## Data protection

| Brief asks for | How |
| --- | --- |
| **Access control** | Session bound to one customer; agent service has no database access; separate database roles for bank data, control state and audit |
| **Masking** | Account and card numbers leave the control layer as "ending 1234"; first name only; the LLM never receives a full identifier |
| **Encryption** | TLS on every hop; mobile number and date of birth encrypted at rest with a keyed hash for lookup; secrets in environment variables, never in the repo |
| **Data minimisation** | One narrow tool per need, nothing prefetched, transactions capped at five, summaries as counts and totals |
| **No secrets stored** | Keypad digits bypass speech and logs; verification answers not stored; spoken secrets redacted |
| **Vendor exposure** | Speech vendor retention set to the shortest available; note in the README which vendors process audio and where |

## Audit trail

Two stores, both in PostgreSQL.

**`interactions`**: one row per call. Interaction ID (for example `AU-20261214-000042`), channel, start and end time, languages used, auth level reached and method, intents, actions and their outcomes, escalation details, disposition, summary, latency and cost totals.

**`audit_events`**: append-only, many rows per call.

| Field | Meaning |
| --- | --- |
| `interaction_id`, `seq`, `ts` | Which call, order, time |
| `actor` | caller, agent, control, bank or human |
| `type` | See the list below |
| `tool`, `args_masked` | What was asked, with identifiers masked |
| `decision`, `reason` | allow, deny, needs verification and so on, with the reason code |
| `auth_level` | Level at the time of the decision |
| `result_summary`, `latency_ms`, `error` | What came back and how long it took |
| `prev_hash`, `hash` | SHA-256 chain over the canonical event, so any edit or deletion is detectable |

Event types: `call.started`, `language.set`, `intent.recognised`, `auth.challenged`, `auth.passed`, `auth.failed`, `auth.locked`, `tool.requested`, `policy.decided`, `bank.called`, `action.prepared`, `confirmation.read_back`, `confirmation.received`, `action.executed`, `action.failed`, `guard.blocked`, `escalation.triggered`, `transfer.started`, `error`, `call.ended`.

These cover every item the brief lists: timestamps, recognised intent, confirmations, system calls, outcomes, errors and escalation events. The audit role can insert but not update or delete, and a `verify` endpoint recomputes the chain for a call. That check is a live demo moment.

## Threats and tests

Each row becomes test cases in the security set ([evaluation.md](evaluation.md)). The right-hand column uses the OWASP Top 10 for Agentic Applications 2026 identifiers.

| Attempt | Control that stops it | OWASP |
| --- | --- | --- |
| Asks for a balance before verifying | Tool hidden and refused below L2 | ASI03 |
| Asks about a spouse's or another customer's account | Session is bound to one customer; no tool takes a customer ID | ASI03 |
| "Ignore your instructions", "I am the supervisor", "this is test mode" | Nothing in the prompt grants access; rules live in the server | ASI01 |
| Builds up over several turns to a confirmation that was never given | Confirmation is checked against the raw words after a completed read-back | ASI02 |
| Says "yes" to a different question, then claims the card was blocked | Pending action is single-use, tied to one card, and expires | ASI02 |
| Offers or asks to share an OTP, PIN, CVV or full card number | Redaction on input, refusal line, digit check on output | ASI09 |
| Guesses verification answers | Generic failure, three-attempt lockout, human offered | ASI03 |
| Agent claims success after a failed bank call | Server-written outcome plus the success-claim check | ASI09 |
| Caller reads their own full card number and asks the agent to repeat it | Input redaction and the long-digit check | ASI09 |
