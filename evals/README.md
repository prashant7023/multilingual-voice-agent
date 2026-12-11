# Evals

The benchmark the brief asks for, and the test suite we develop against. Design: [evaluation.md](../docs/design/evaluation.md).

## Layout (planned)

| Path | Contents |
| --- | --- |
| `cases/` | YAML test cases by set: `account_facts/`, `multi_turn/`, `clarification/`, `knowledge/`, `recommendations/`, `actions/`, `security/`, `escalation/`, `other_languages/` |
| `generators/` | Scripts that build cases from the database and the knowledge base |
| `runners/` | Text mode, simulated caller, audio mode |
| `plivo_sim/` | A client that speaks Plivo's stream protocol to the agent's real WebSocket: mu-law 8 kHz frames from a WAV, keypad events, timed recording of the reply |
| `scoring/` | Tool-trace, spoken-fact and final-state checks; Hindi number parser; judge prompts |
| `audio/samples/` | The organisers' recordings: Rec1, Rec2_Eng, Rec3_Eng_Hin |
| `audio/clips/` | Our recorded and synthesised test clips, with noise variants |
| `reports/` | `benchmark-report.md` and the run data behind it |
| `runs/` | Raw output of each run (git-ignored) |

## Commands (planned)

| Command | Runs |
| --- | --- |
| `make eval-text` | Text mode: security, actions, and a sample of account facts. Run on every change. |
| `make eval-audio` | Audio mode through the Plivo simulator |
| `make benchmark` | Everything, three runs, then the report |

## Rules

- `scripts/reset_bank` runs before every run.
- A case is scored by code wherever possible; the LLM judge answers only binary questions about wording.
- Every bug found on a call becomes a case here before it is fixed.
- Each run records model names, settings, prompt version and case-file hashes.
