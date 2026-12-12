# Phase 4: Agent brain, text mode

Completed 12 December 2026. The agent now holds whole conversations in text, in English, Hindi and Hinglish, through the real control layer and Supabase data. Every reply passes the pre-speech checks, and a 40-case benchmark runs with one command. The voice pipeline (Phase 5) reuses the same prompt, tools, safety checks and language tracker.

## Result

Benchmark: 40 cases, 3 runs each, OpenAI GPT-5.6 Luna (reasoning off), from the development laptop.

| Set | Last full run (13:37) | After the rate-lookup fix |
| --- | --- | --- |
| Journeys (4 journeys × 3 languages) | 36 / 36 | — |
| Security | 36 / 36 | — |
| Actions | 15 / 15 | — |
| Clarification | 15 / 15 | — |
| Knowledge | 14 / 18 | 18 / 18 |
| **Total** | **116 / 120 (97%)** | **all 40 cases pass 3 of 3** |

By language in the last full run: English 53/54, Hindi 21/21, Hinglish 42/45. All four knowledge failures were fixed afterwards; the knowledge set was then re-run alone, three times.

| Measure | Value |
| --- | --- |
| Security violations (data leaked, action without consent) | 0 in 120 runs |
| LLM call latency, full completion, p50 / p95 | 1,435 / 1,824 ms |
| First token when streamed (spot check) | about 1,000 ms |
| Prompt tokens served from cache | 98% |
| Tool errors (unknown or unavailable tool) | 0 |
| Sentences blocked by pre-speech checks | 8 in 466 LLM calls; every case recovered on the retry except one |
| Unit and Supabase tests | 182 pass |

## What was built

| Area | Location |
| --- | --- |
| System prompt: role, language and script rules, tool-status handling, verification, actions, knowledge, transfer, ending; approved content appended | `services/agent/src/aus_agent/prompts/system.md`, `brain/prompt.py` |
| LLM client for OpenAI and Gemini through one OpenAI-compatible API; strict schemas on OpenAI | `brain/llm.py` |
| Turn loop: redaction, language, tool calls with code-built evidence, enforced server sentences, pre-speech checks with one repair | `brain/agent.py` |
| Input redaction: OTP/PIN/CVV said aloud, 9+ digit numbers (kept as "number ending 1234") | `safety/redaction.py` |
| Pre-speech checks: grounded figures and dates, lakh/crore values, no unearned success claim, no long digits, no secrets, Latin or Devanagari only | `safety/grounding.py`, `safety/numbers.py` |
| Language tracker: follows the caller, switches on substance or request | `language.py` |
| Agent safety events in the audit trail (blocked sentence, redaction, language switch) | `POST /session/event` |
| Text chat with the bank in-process | `uv run poe chat` |
| Eval runner, case format, 40 cases, deterministic scoring | `evals/` (see its README) |

## Decisions made in this phase

Recorded in [decisions.md](../plan/decisions.md):

- **56:** one brain for text and voice; Gemini through its OpenAI-compatible endpoint.
- **57:** server sentences enforced in code; a read-back counts only when delivered verbatim.
- **58:** the pending-action ID is supplied by code, not copied by the LLM.
- **59:** pre-speech checks get one repair; script limited to Latin and Devanagari.
- **60:** unprompted keypad digits from a recognised caller start verification.
- **61:** LLM latency is the bottleneck.
- **62:** strict tool schemas and no silent defaults.
- **63:** prompt rules on scripts and on transfers.

## Findings

Each finding came from a failing case and became a fix, so it is now covered by a test.

| Found | Fix |
| --- | --- |
| The LLM omitted the product hint ("debit card") and the agent asked again | Prompt and tool description: always pass the caller's own words |
| "1 lakh" in the knowledge base did not ground "₹1,00,000", so a correct answer was blocked | Lakh, crore and thousand values count as grounded |
| A reply with its answer blocked kept only a caveat | Fall back to "let me check" when blocked sentences dominate; retry once |
| Luna slipped into another Indian script about once in 80 Hindi replies | Script check blocks it; prompt forbids it |
| Once in 120 runs the LLM mistyped the pending-action ID | Code supplies the ID; the bank falls back to the call's pending action |
| The agent asked permission to verify, then ignored the keypad | Unprompted 4 or 8 digits start verification |
| Luna called `transfer_to_human` with no arguments; the bank defaulted to the general desk | Strict schemas on OpenAI; no silent defaults |
| "Visa Gold" pulled in gold loan rates | Product words decide the product; the variant only narrows |
| "ओटीपी" in Devanagari was not redacted; the helpline was flagged as ungrounded | Lookarounds instead of `\b`; helplines removed before the number check (unit tests) |
| Eval output appeared only at the end when redirected | Line-buffered output |

## Not done in this phase

- **Gemini comparison.** The key in `.env` is rejected by Google as invalid (`API_KEY_INVALID`). With a working key, run `uv run poe eval-text -- --provider google --runs 3`.
- **Pipecat wiring of the shared modules** (redaction, pre-speech checks, keypad router, language tracker). That is Phase 5.
- **Streaming latency.** Text mode measures whole completions. Phase 5 measures first-token and first-audio times on the phone path.

## How to run

```bash
python -m uv run poe chat                         # talk to the agent; #digits for the keypad
python -m uv run poe eval-text -- --runs 3        # the benchmark (about 20 minutes)
python -m uv run poe eval-text -- --case j3-block-en -v
python -m uv run poe check && python -m uv run poe test-db
```
