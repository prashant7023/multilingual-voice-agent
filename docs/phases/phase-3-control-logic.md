# Phase 3: Bank and control logic

Completed 12 December 2026. All 16 tools now work over HTTP against the synthetic bank in Supabase, behind the control layer: sessions, verification, policy, two-step card actions, masking and a tamper-evident audit chain. No API keys are needed yet.

## Result

| Check | Result |
| --- | --- |
| Lint and tests | Clean; 158 tests pass, 8 of them against Supabase |
| End-to-end journeys over HTTP | 5 pass: personal information, card block and unblock, lockout, unregistered caller, demo phone binding |
| Audit chain | Intact after a full call (67 events); editing, deleting or re-salting any event is detected |
| Tool latency from the laptop to Mumbai | Balance lookup 132 ms p50, rate lookup 73 ms p50, with realistic pauses between calls (was 381 and 258 ms) |

## What the journeys prove

| Rule | Shown by |
| --- | --- |
| No data before verification | Balance request at L1 returns `needs_verification` |
| Generic failure, lockout across calls | Three wrong keypad answers lock the customer; a new call is refused too; no message names the wrong field |
| Ask, don't guess | Two accounts and no hint returns the options, not a balance |
| Own data only | Hinting at another customer's account number returns `not_found`; no tool takes a customer ID |
| Consent decided in code | Confirm before the read-back finishes, an unclear reply and a "no" all leave the card unchanged |
| Nothing announced that did not happen | The outcome sentence and reference come from the database change; a repeated confirm returns the same reference |
| Risk-increasing actions need step-up | Unblock is refused at L2; it works after the one-time code is typed |
| Pending actions belong to one call | Another call confirming the same pending ID is refused |
| Full numbers never leave | Balance responses carry "ending 2752", never the account number |
| Tamper-evident trail | Chain verification passes after the call |

## What was built

| Area | Location |
| --- | --- |
| Session store: caller recognition by number or demo binding, in-memory cache with write-through | `control/sessions.py` |
| Verification: keypad and spoken factors, lockout, one-time codes | `control/verification.py` |
| Two-step card actions with row locking, state checks, idempotent confirm, simulated SMS | `control/actions.py` |
| Yes / no / unclear from the caller's words or keypad | `control/confirmation.py` |
| Server-written sentences in English and Hindi | `control/phrases.py` |
| Product matching from what the caller said | `control/resolve.py` |
| Seven data tools with grounding facts and server-side arithmetic | `control/handlers/data.py` |
| Rate lookups and passage search | `knowledge/store.py`, `control/handlers/knowledge.py` |
| Transfer packet for the human desk, end of call | `control/handlers/session_tools.py` |
| Hash-chained audit writer with batched and background writes | `audit/writer.py`, `audit/chain.py` |
| Indian money and date formats | `packages/shared/src/aus_shared/formatting.py` |
| Routes: session start, end, keypad; demo bindings and SMS inbox; chain verification | `api/` |
| Migration 0006: interaction ID sequence, session keypad state and disposition | `db/sql/006_control_runtime.sql` |

## Decisions made in this phase

Recorded in [decisions.md](../plan/decisions.md):

- **50:** no Anthropic models; OpenAI GPT-5.6 Luna, compared with Gemini 3.6 Flash in Phase 4.
- **51:** cloud APIs, not local models.
- **52:** faster tool calls through no pool reset and background post-execution audit writes.
- **53:** one-time codes only in memory.
- **54:** keypad factor chosen by digit count.
- **55:** confirmation word rules.

## Findings

- **asyncpg's pool reset cost a round trip on every query.** Switching it off halved tool latency.
- **Back-to-back calls queue behind background audit writes.** That doesn't matter in a real conversation, where tool calls are seconds apart, but a load test should account for it.
- **"Mat karo" contains "karo"**, so verb words alone can't count as yes.

## Phase 4 depends on

- The agent attaching `TurnEvidence` (raw transcript, read-back finished, keypad digit) to each tool call.
- The keypad router calling `/session/keypad` and switching the LLM's tool list when `auth_level` reaches 2.
- The pre-speech checks using each result's `facts`.

## How to run

```bash
python -m uv run poe db-migrate      # applies 0006
python -m uv run poe check           # lint + unit tests
python -m uv run poe test-db         # Supabase tests, including the journeys
python -m uv run poe bank            # http://localhost:8001/docs lists every route
```
