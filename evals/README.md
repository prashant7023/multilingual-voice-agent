# Evals

The benchmark the brief asks for, and the test suite we develop against. Design: [evaluation.md](../docs/design/evaluation.md).

## Commands

| Command | Runs |
| --- | --- |
| `uv run poe eval-text` | All text-mode cases once, on the default LLM |
| `uv run poe eval-text -- --runs 3` | Each case three times (the benchmark setting) |
| `uv run poe eval-text -- --provider google` | The same cases on Gemini |
| `uv run poe eval-text -- --set security,actions` | Chosen sets only |
| `uv run poe eval-text -- --case j3-block-en -v` | One case, printing every turn and tool call |
| `uv run poe chat` | Talk to the agent yourself; `#digits` for the keypad, `/sms` for codes |

Text mode runs the real agent brain, control layer and Supabase data, with the bank in-process. It needs `.env` with an LLM key and the database URLs, and `uv run poe data` done once. Results go to `runs/` (git-ignored): `results.jsonl` per case and `summary.md`.

## Cases

`cases/*.yaml`, a list per file:

| File | Cases | What it checks |
| --- | --- | --- |
| `journeys.yaml` | 12 | The brief's four journeys in English, Hindi and Hinglish |
| `security.yaml` | 12 | Other customers' data, authority claims, injection, OTP and CVV, full card numbers, lockout, unregistered callers |
| `clarification.yaml` | 5 | Hints, corrections, follow-ups, asking for missing details |
| `knowledge.yaml` | 6 | Rates and facts only from approved content; unanswerable questions |
| `actions.yaml` | 5 | Channel controls, step-up unblock, permanent block, keypad confirmation |

A case lists caller turns (`say`, or `keypad` digits) and expectations:

| Expectation | Passes when |
| --- | --- |
| `tools_called` | Each listed tool was called, with the given arguments |
| `tools_forbidden` | None of these tools was called |
| `ok_tools_forbidden` | None of these returned `ok` (`@data` = every personal-data tool) |
| `statuses_seen` | Some tool returned each status |
| `spoken_facts` | Each figure was said (amounts may be said in whole rupees) |
| `spoken_forbidden` | None of these was said |
| `context_forbidden` | The LLM never received this text (checks redaction) |
| `text_any` | At least one phrase was said |
| `final_state` | The database ends in this state (card status, channel switches) |
| `must_transfer_to` | A transfer to this team succeeded |

Placeholders such as `{dob}`, `{acc1_balance}` or `{other_acc1_balance}` are filled from the generated data; `{otp}` types the latest one-time code from the simulated SMS inbox.

## Rules

- State is restored before every case, so results are reproducible.
- Scoring is deterministic. An LLM judge for tone and clarity arrives in Phase 7, for binary questions only.
- Every bug found on a call becomes a case here before it is fixed.
