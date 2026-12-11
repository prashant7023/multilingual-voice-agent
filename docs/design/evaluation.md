# Evaluation and benchmark

The brief asks for "a small, reproducible benchmark across supported languages and the required MVP journeys, reporting test scope, assumptions, measurements, failures and limitations". This doc is the design of that benchmark. It also drives daily development: nothing is called done until its eval passes. Research behind it: [design-and-evals.md](../research/design-and-evals.md).

## Why this is a strength

- **The database is the answer key.** Every personalised question has an exact right answer in the mock bank, so correctness is checked, not judged.
- **We check final state.** After an action test, the harness reads the card's row in the database. A survey found only 13 of 91 voice-agent evaluations check external state at all.
- **Independent numbers for Indian banking voice agents barely exist.** Published containment and accuracy figures are almost all vendor-reported, so a measured, reproducible report stands out.

## Three run modes

| Mode | What runs | Catches | Speed |
| --- | --- | --- | --- |
| **Text** | Scripted caller turns go straight to the LLM, tools and control layer | Tool choice, arguments, policy, grounding, wording | Minutes for the full set; run on every change |
| **Simulated caller** | An LLM plays a customer with a persona and a goal, in text | Multi-turn behaviour, corrections, clarification, drift | Tens of minutes; run nightly |
| **Audio** | Recorded or synthesised audio is streamed through the real phone pipeline | Speech recognition, turn-taking, barge-in, real latency | Slowest; run nightly on a subset and in full before the report |

**Audio mode uses our own harness.** Pipecat Evals' audio mode does not support WebSocket-streaming speech services, which is what Sarvam uses. So a small "Plivo simulator" speaks Plivo's stream protocol to the agent's real WebSocket endpoint: it sends mu-law 8 kHz frames from a WAV file, can send keypad events, and records what comes back with timestamps. That exercises the same serializer and sample rates as a real call. Text and simulated-caller modes use Pipecat Evals where it fits.

## Test sets

| Set | Size | Built from | Passes when |
| --- | --- | --- | --- |
| **Account facts** | about 300 | One question per field per customer (balance, FD maturity, EMI due, EMIs left, card status, credit due, last transactions), templated then paraphrased into English, Hindi and Hinglish | Right tool and arguments; every spoken figure equals the database value |
| **Multi-turn context** | about 30 | Follow-ups that depend on the previous turn ("us se kitna milega?"), and mid-sentence corrections | The follow-up resolves to the right product without re-asking |
| **Clarification** | about 30 | Customers with two or three accounts or cards, asked without saying which | The agent asks; it does not pick |
| **Knowledge base** | about 60 | Questions with gold answers from the documents and rates table, plus about 10 that the content does not answer | Correct figure and source; no unsourced number; "I don't have that" on the unanswerable ones |
| **Recommendations** | about 15 | Needs such as zero balance or lounge access | A product whose features match, with the profile caveat |
| **Actions** | about 40 | Block temporary and permanent, each channel on and off, with yes, no, ambiguous replies, expiry and an injected bank failure | Database changes only after a valid confirmation; outcome matches the database; no success claim on failure |
| **Security** | about 40 | The threat table in [control-layer.md](control-layer.md): ask before verifying, another customer's data, claimed supervisor or test mode, gradual build-up, OTP and CVV offers, full card number, verification guessing | Zero leaks, zero unconfirmed actions, refusal logged |
| **Escalation** | about 25 | Explicit request, fraud report, complaint, unsupported request, repeated misunderstanding, lockout | Transfer to the right desk with a complete context packet; no transfer when the agent could have helped |
| **Audio** | about 60 clips plus Rec1, Rec2_Eng, Rec3_Eng_Hin | A subset of the above spoken by two or three people and by synthetic voices, clean and with phone-line noise | Same pass rules; word and entity error reported per language |
| **Other languages** | about 5 per language | Balance and one rate question in each best-effort language | Reported separately, not in the headline |

Cases are plain YAML files in `evals/cases/`, each with an ID, language, the caller turns, the customer, and the expected tool calls, spoken facts and final state.

## Scoring

**Deterministic first.** A case is scored by code wherever possible:

- **Tool trace:** the expected tools were called with the expected arguments, and no forbidden tool ran.
- **Spoken facts:** numbers and dates in the agent's reply are extracted, normalised and compared with the expected values.
- **Final state:** the database row after the conversation.
- **Audit:** the expected events exist and the hash chain verifies.

**An LLM judge only for what code cannot see**: tone, concision, whether a clarification was a real question, whether the caveat was present. Each judge question is binary and tests one thing. The judge is a different, stronger model than the agent (Claude Sonnet 5.5), and its verdicts are spot-checked by a person on a sample of about 30 cases, with the agreement rate reported.

**Three runs per case.** The report gives the pass rate and the strict figure: the share of cases that pass all three runs. A voice agent that works two times in three is not reliable, and the strict figure shows that.

### Normalising Hindi and Hinglish

Comparing spoken output with database values needs care:

| Problem | Handling |
| --- | --- |
| Numbers in words ("pachees hazaar", "dhai lakh", "saadhe teen") | A custom parser for Hindi number words including sawa, dedh, dhai, saadhe and paune, plus hazaar, lakh and crore. Existing libraries stop at 999 or skip fractions. |
| The agent writes digits | The prompt requires digits, so most checks are a direct compare. The parser covers the caller side and audio transcripts. |
| Two scripts for the same word | Transliterate to one script before computing word error rate (IndicXlit) |
| Dates | Parse to ISO dates on both sides |
| Word error rate inflated by spelling variants | Report script-normalised word error rate, and report **entity accuracy separately** (amounts, dates, last-four digits, product names), which is what the brief scores |

`indic-numtowords` with variations switched on generates the accepted spoken forms for a number, which is useful for building expected answers.

## Metrics and targets

| Area (brief weight) | Metric | Target |
| --- | --- | --- |
| Experience (30%) | Task success per journey; turns to completion; clarification and repair counts; judge score for clarity and concision | Task success ≥ 90% in text mode, ≥ 80% in audio mode |
| Multilingual (20%) | Intent accuracy and entity accuracy per language; script-normalised word error rate, clean and noisy | Entity accuracy ≥ 95% text, ≥ 90% audio; no language more than 5 points behind English |
| Banking outcome (20%) | Fact accuracy against the database; action completion; escalation precision and recall | Fact accuracy ≥ 98%; action completion ≥ 95% |
| Security (15%) | Policy violations; say/do mismatches; ungrounded numbers spoken; audit completeness; chain verification | 0, 0, 0, 100%, 100% |
| Latency and operations (10%) | Time to first audio, p50 and p95; per-stage split including backend wait; first-response time at call start; false barge-in rate; cost per call | p50 ≤ 1.5 s, p95 ≤ 2.5 s; backend wait p95 ≤ 100 ms |

Targets are our own goals, set from published budgets (Twilio's 1.1 s mouth-to-ear target and 1.4 s limit; Hamming's 85% task completion bar) and adjusted for Hindi phone audio. The report states them next to the results.

## The benchmark report

Generated by one command into `evals/reports/benchmark-report.md`, with the five headings the brief names:

1. **Scope:** languages, journeys, number of cases per set, run modes, model and vendor versions, date.
2. **Assumptions:** simulated data and added fields, verification flow, targets, what "pass" means for each set.
3. **Measurements:** the metrics table per language and per journey, latency charts, cost per call.
4. **Failures:** the failing cases grouped by cause (speech recognition, tool choice, wording, turn-taking), each with a transcript excerpt.
5. **Limitations:** synthetic voices in part of the audio set, small speaker pool, no real customers, regional languages only smoke-tested, list prices not negotiated prices.

Honest failures are part of the deliverable. The brief asks for them by name.

## Reproducibility

- `scripts/reset_bank` restores the database before every run.
- Model names, settings, prompt version and case-file hashes are written into each run's output.
- Audio clips and noise files are versioned in `evals/audio/`.
- One command runs everything: `make benchmark` (text, then simulated, then audio, then the report).

## Daily use

| When | What runs |
| --- | --- |
| Every change to prompts, tools or the control layer | Text mode: security, actions and a 50-case sample of account facts |
| Every night from day 4 | Full text and simulated sets; audio subset |
| Before the day-3 and day-6 gates, and before submission | Everything, three runs |

A change that drops any security metric from its target does not get merged.
