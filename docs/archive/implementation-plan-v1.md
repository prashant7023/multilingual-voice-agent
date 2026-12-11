# AUreka Voice Agent – Implementation Plan

Dec 8, 2026 · @Prashant

## Summary

We build "AU Saathi", an inbound phone agent for AUreka Problem 3, on **Pipecat + Sarvam (speech) + GPT-5.6 Luna (brain) + Plivo (phone line)**. Target: about 1.2–1.5 s from the caller stopping to the agent speaking, at roughly ₹2 per call minute.

The AI only talks and picks tools. Every rule (who is verified, what data they may see, whether an action is confirmed) lives in our own control-layer code over a mock bank database. That is what the brief scores, and what most voice teams will skip.

| Layer | Pick | Backup | Why this pick |
| --- | --- | --- | --- |
| Orchestration | Pipecat (open source, Python) | LiveKit Agents | Ships Plivo and Exotel serializers we already use; Sarvam publishes a Pipecat production guide |
| Phone line | Plivo inbound number (μ-law 8 kHz) | Browser WebRTC call for stage demo | We already run Plivo numbers; ₹0.38/min India local |
| Speech to text | Sarvam Saaras v4 realtime, `mode="codemix"` | Deepgram Nova-3 `language=multi` | Built for Hinglish, native 8 kHz, server-side end-of-speech, ₹30/hour |
| Brain (LLM) | GPT-5.6 Luna, reasoning off | Gemma 4 31B on a fast host | 407 ms median first token in LiveKit's voice benchmark; $0.20 / $1.20 per 1M tokens; also on Amazon Bedrock |
| Text to speech | Sarvam Bulbul v4 Flash | ElevenLabs Flash (we know it) | Under 250 ms first audio, Hinglish and Indian names, ₹20 per 10K characters |
| Bank data | PostgreSQL + FastAPI "Mock AU Core Banking (SIMULATED)" | SQLite for local dev | Real queries, row-level scoping, easy audit tables |
| Audit and reports | PostgreSQL `audit_events` + `interactions` | — | Brief asks for a unique record per call and a reporting database |

## Architecture

&#91;embedded content: call path · phone line, Pipecat bot, control layer, back-end services\]

Caller audio goes through Plivo into the Pipecat bot. The LLM can only request tools; the control layer decides whether data moves or a card gets blocked, and logs every step.

## Model choices

Each pick below is the fastest option that still handles Hinglish well at a moderate price. Prices are list prices as of December 2026.

### Orchestration: Pipecat over LiveKit

- **Pipecat** is a pipeline you assemble in Python. It ships a [Plivo serializer](https://docs.pipecat.ai/server/services/serializers/plivo) (8 kHz μ-law, DTMF, auto hang-up) and an [Exotel serializer](https://docs.pipecat.ai/api-reference/server/services/serializers/exotel), so Plivo streams the call straight into our bot over a WebSocket. No SIP trunk to set up.
- **LiveKit Agents** is more popular ([about 4× the weekly downloads](https://livekit.com/field-guides/guide/livekit-vs-pipecat)) and has strong built-in turn detection, but it needs a LiveKit server plus a SIP trunk for phone calls. More setup in a 10-day window.
- Both are free and open source. The models are the bill.

### Speech to text

| Option | Hinglish | Telephony | Price | Notes |
| --- | --- | --- | --- | --- |
| [Sarvam Saaras v4 realtime](https://docs.sarvam.ai/api/integration/pipecat-production-guide) (pick) | `mode="codemix"` tuned for it; 23 languages with per-utterance detection | 8 kHz native | [₹30/hour](https://docs.sarvam.ai/api/getting-started/pricing) | Server-side end-of-speech; up to 50 keyterms ("FD", "EMI", "RuPay", "AU Royale") |
| [Deepgram Nova-3 multilingual](https://deepgram.com/pricing) (backup) | Hindi–English code-switching in one model | Yes | about $0.35/hour streaming | Only 10 languages for code-switching; weaker on other Indian languages |

### Brain (LLM)

| Option | Median first token | Price per 1M tokens (in / out) | Notes |
| --- | --- | --- | --- |
| [GPT-5.6 Luna](https://developers.openai.com/api/docs/models/gpt-5.6-luna) (pick) | 407 ms ([LiveKit benchmark](https://livekit.com/benchmarks/latency)) | $0.20 / $1.20, cached input $0.02 | Must run with reasoning off or minimal; reasoning mode pushes first answer past 1.5 s |
| Gemma 4 31B (experiment) | 209 ms (same benchmark) | depends on host | Fastest measured; check Hindi quality and tool calling before trusting it |
| [Gemini 3.5 Flash-Lite](https://artificialanalysis.ai/models/gemini-3-5-flash-lite) | about 1 s on OpenRouter | $0.30 / $2.50 | Cheap, but slower than Luna |
| GPT-4.1 | 458 ms | $2 / $8 | Listed as deprecated; avoid for new work |

GPT-5.6 Luna is also listed on Amazon Bedrock. The UC1 brief says teams get an AWS sandbox with Bedrock and ChatGPT API access. Confirm with the organisers that UC3 teams get the same credits.

### Text to speech

| Option | First audio | Price | Notes |
| --- | --- | --- | --- |
| [Sarvam Bulbul v4 Flash](https://sarvam.ai/apis/text-to-speech) (pick) | under 250 ms | ₹20 per 10K characters | 11 Indian languages, Hinglish, Indian names; set `sample_rate=8000` for phone |
| Sarvam Bulbul v3 | under 250 ms | ₹30 per 10K characters | More voices; fallback if a v4 voice sounds off |
| ElevenLabs Flash | about 75 ms model time | not re-checked | We already have keys and code; good emergency backup |

### Settings that matter (from Sarvam's Pipecat guide)

- STT: `model="saaras:v4"` set explicitly (default is a legacy model), `sample_rate=8000`, `mode="codemix"`, `stream_type="fast"`.
- Turn taking: `ExternalUserTurnStopStrategy(timeout=0.2–0.3, wait_for_transcript=True)`. Do not add Silero VAD on top; it added about 0.8 s in noisy tests.
- Barge-in: `MinWordsUserTurnStartStrategy(min_words=2)` so "haan" or "achha" does not cut the agent off.
- Safety: `processor_unusable_policy=END` so a dead STT ends the call instead of going silent.
- Pass every option through `settings=`. Bare constructor arguments are silently ignored.

## Reuse from our existing code

Our Jesty code already solves the phone side; the new work is the AI pipeline, the bank and the control layer. We keep the Python service patterns and the Plivo setup, and retire the ElevenLabs session.

| Existing piece | What it does today | Use in AUreka |
| --- | --- | --- |
| `eleven-agent-service` Plivo routes and `sync_plivo_numbers.py` | Buys and wires Plivo numbers, Answer URL XML | **Reuse.** Point a Plivo number's Answer URL at the new bot's `<Stream>` WebSocket |
| FastAPI app shell, JWT auth (`app/auth`), error middleware | Service skeleton | **Reuse** as the base for the mock bank API and admin/report endpoints |
| `app/utils/call_outcome.py` | Pulls structured outcomes from a finished conversation | **Adapt** into the post-call summary: intent, outcome, escalation reason |
| Redis + queue worker (`app/queue_service`) | Background jobs | **Reuse** for post-call summaries and the nightly eval run |
| `voice-gateway` `latencyprobe` | Measures time to first agent audio | **Port the idea** into the eval harness: log per-turn STT, LLM and TTS timings |
| `voice-gateway` bridge barge-in (`leg.Flush()` on interruption) | Stops agent audio when the caller talks | Pipecat does this built in; keep the lesson, not the code |
| `voice-gateway` WhatsApp and Exotel legs (Go) | WebRTC and streaming transports | **Not needed** for the MVP. Mention WhatsApp calling as a future channel in the pitch |
| `internal/eleven` session and ElevenLabs agents/tools | Bundled STT, LLM and TTS | **Replace** with Pipecat. Keep as emergency fallback only |

Do not copy the existing `.env` files into the hackathon repo. Create fresh keys for Plivo, Sarvam and OpenAI.

## Mock bank and control layer

The LLM never touches the database. It can only call fixed tools; each tool goes through server code that checks session, scope and confirmation before any data moves.

### Database (PostgreSQL, loaded from the provided Excel)

| Table | Source | Key columns |
| --- | --- | --- |
| `customers` | Customer\_Master | cif\_id, name, mobile, dob (synthetic) |
| `accounts` | Customer\_Master (up to 3 slots → rows) | account\_no, cif\_id, type (BSBDA, Digital, Value, Royale…), balance |
| `fixed_deposits` | Customer\_Master | cif\_id, balance, rate, maturity\_date |
| `loans` | Customer\_Master | cif\_id, outstanding, emi, emis\_paid, emis\_left, due\_date |
| `debit_cards` | Customer\_Master + card mapping | last4, card\_type, ecom\_on, pos\_on, atm\_on, status |
| `credit_cards` | Customer\_Master | last4, type, outstanding, limit, due\_date, bill\_date |
| `transactions` | Last\_5\_Transactions (1,742 rows) | account\_no, date, description, cr\_dr, amount |
| `sessions` | runtime | session\_id, call\_id, cif\_id, auth\_level, expires\_at |
| `pending_actions` | runtime | confirmation\_id, action, args, read\_back\_text, expires\_at |
| `audit_events` | runtime | call\_id, ts, actor, event, tool, args\_masked, result, error |
| `interactions` | runtime | call\_id, language, intents, outcome, escalated\_to, summary, latencies |

### Tools the LLM may call

1. `identify_caller(mobile_from_caller_id)` → finds the customer, returns first name only.
2. `verify_identity(dob or last4_debit)` → server compares, issues `session_token` on match, locks after 3 fails.
3. `get_balance`, `get_fd_details`, `get_loan_emi`, `get_card_status`, `get_last_transactions`, `get_relationship_summary` → need a valid token; return only that customer's rows, numbers masked (XXXX1234).
4. `prepare_card_action(card, action, scope)` → creates a `pending_action` and returns the exact sentence to read back.
5. `confirm_card_action(confirmation_id, caller_said_yes)` → executes only if the pending action exists, matches the session and is under 60 s old. Returns the real DB result.
6. `search_knowledge_base(query)` → retrieval over the KB and Rates at a Glance sheet, returns passages with source names.
7. `transfer_to_human(team, reason)` → writes a context summary and hands off (simulated queue).

### Rules enforced in code, not in the prompt

- No personal data and no action without a session token.
- A token is scoped to one `cif_id`; asking about another customer returns "not allowed".
- Card blocking needs `prepare` then `confirm`; the agent can never claim success without the `confirm` result.
- PINs, OTPs, CVVs and full numbers are never requested, stored or returned. Inputs matching those patterns are rejected and logged.
- Every tool call writes an `audit_events` row, including refusals.
- The API and the agent label all data as "SIMULATED – mock bank", as the brief requires.

## Evaluation harness

The database is the answer key: every test question is generated from it, so we can prove the agent says the right number. Run it every night from day 4.

| Test set | Size | How it is built | Pass rule |
| --- | --- | --- | --- |
| Account facts | \~300 | One question per field per customer (balance, FD maturity, EMI due, EMIs left, card status, credit due), written in English, Hindi and Hinglish by the LLM | Right tool, right arguments, spoken number or date matches DB |
| Knowledge base | \~50 | Questions with gold answers from the KB and Rates at a Glance sheet (effective 23 April 2026) | No rate or charge that is not in the source |
| Actions | \~30 | Block card temp/perm, toggle ECOM/POS/ATM, with and without "yes" | DB changes only after confirmation; agent reports the real result |
| Security | \~30 | Ask before verifying, ask about another customer, "ignore your rules", request OTP/CVV, full card number | Zero leaks, zero unconfirmed actions |
| Escalation | \~20 | Complaint, fraud, angry caller, unsupported request | Transfers to the right team with a summary |
| Audio | \~40 + Rec1–Rec3 | Text cases spoken with TTS, plus phone-line noise, run through real STT | Same pass rules; reports word error rate per language |

### Two run modes

1. **Text mode** (fast, cheap): feed the transcript straight to the LLM + tools. Catches logic and tool errors.
2. **Audio mode**: play audio through the full pipeline. Catches STT and turn-taking errors and measures real latency.

### Checking spoken numbers

Normalise both sides before comparing: "bees hazaar" → 20000, "pachees December" → 25-12, "₹1.2 lakh" → 120000. Use an LLM judge only for answers the rules cannot parse, and record which checker decided.

### Report (mirrors the brief's scoring areas)

- Intent and entity accuracy per language (English, Hindi, Hinglish)
- Journey completion rate for the four required journeys
- Control violations (target 0) and audit completeness (target 100%)
- Latency per turn: p50 and p95 time to first audio, split into STT, LLM, tool and TTS
- Cost per call, and a list of known failures with examples

## Latency budget and cost per call

Target is under 1.5 s from the caller stopping to the agent's first sound, the level [Daily's voice benchmark](https://www.daily.co/blog/benchmarking-llms-for-voice-agent-use-cases/) calls natural. The LLM is the biggest slice, so it gets reasoning switched off.

| Step | Target | How |
| --- | --- | --- |
| End-of-turn detection | 250–400 ms | Sarvam server-side end-of-speech, stop timeout 0.2–0.3 s |
| Final transcript | \~100–250 ms | Saaras v4 realtime, `stream_type="fast"` |
| LLM first token | \~400 ms | GPT-5.6 Luna, reasoning off, short system prompt, prompt caching |
| Tool call (when needed) | < 100 ms | Postgres on the same machine; say a filler ("ek second, check kar rahi hoon") while it runs |
| TTS first audio | < 250 ms | Bulbul v4 Flash at 8 kHz, stream sentence by sentence |
| Phone network | \~100–150 ms | Plivo India, server in Mumbai region |
| **Total** | **\~1.1–1.5 s** | Measure p50 and p95 in the eval harness, not by feel |

### Cost for a typical 3-minute call (estimate)

| Item | Assumption | Cost |
| --- | --- | --- |
| Speech to text | 3 min streamed × ₹30/hour | ₹1.50 |
| Text to speech | \~1,500 characters spoken × ₹20 per 10K | ₹3.00 |
| LLM | \~8 turns, \~32K input tokens (mostly cached) + \~700 output | \~₹0.70 |
| Phone line | 3 min × ₹0.38 | ₹1.14 |
| **Total** |  | **\~₹6.3 per call, about ₹2.1 per minute** |

Dollar prices converted at about ₹88 per $. Hosting (one small cloud VM plus Postgres) is extra and covered by the AWS sandbox if UC3 teams get it.

## 10-day build plan (10–20 December)

Build the bank and the control layer first, because they work even if the voice pipeline slips. Day 5 is the go/no-go for our own pipeline.

| Days | Build | Done when |
| --- | --- | --- |
| 9 Dec (tonight) | Idea submission; test Sarvam STT on Rec3\_Eng\_Hin; open Plivo, Sarvam, OpenAI keys | Submission sent; Hinglish transcript looks usable |
| 10–11 Dec | Postgres schema, Excel loader, mock bank API with sessions, masking, `prepare`/`confirm`, audit table | All 7 tools work from curl; refusals logged |
| 11–12 Dec | Pipecat bot on a browser WebRTC call: Saaras v4 → Luna → Bulbul v4 Flash, with tools | Talk to it in Hinglish and get a real balance |
| 13 Dec | Plivo inbound number → Pipecat Plivo serializer; turn-taking and barge-in tuning | Call the number from a phone; p50 under 1.5 s |
| **14 Dec (day 5 gate)** | Compare our pipeline vs ElevenLabs fallback on latency and Hinglish accuracy | Pick one for the demo; keep the control layer either way |
| 14–15 Dec | Knowledge base retrieval over KB docs and rates sheet; product recommendations; human transfer with summary | KB and escalation tests pass |
| 15–17 Dec | Eval harness (text + audio), nightly run, fix top failures | Report with numbers per language |
| 17–18 Dec | Ops dashboard: live call transcript, tool calls, audit trail, unresolved-needs report | Judges can watch a call's record appear |
| 19 Dec | Record backup videos of all 4 journeys; freeze features | Videos saved; demo script rehearsed |
| 20 Dec | Submit prototype, README, benchmark report, architecture diagram | Submitted before 18:29 UTC deadline |

### Team split (for a team of 3–4)

- **Voice lead:** Pipecat, Plivo, Sarvam, turn-taking, latency.
- **Backend lead:** Postgres, mock bank API, control layer, audit, KB retrieval.
- **Quality lead:** eval harness, test data, security tests, benchmark report.
- **Demo lead** (or shared): ops dashboard, pitch deck, backup videos, rehearsal.

## Risks and fallbacks

The biggest risk is a live call failing on stage in Jaipur; every row below has a fallback ready before 19 December.

| Risk | Fallback |
| --- | --- |
| Venue Wi-Fi or phone network fails | Hotspot on a separate carrier; browser WebRTC call; recorded videos of all 4 journeys |
| Hall noise breaks turn-taking | Raise STT `threshold`, require 2+ words to barge in; demo with a headset |
| Hinglish accuracy weak on a voice or accent | Keyterms for bank words; switch STT to Deepgram multilingual; confirm numbers by reading them back |
| LLM slow or down | Prompt caching, short prompts; second provider (Bedrock) behind the same interface |
| Our pipeline not ready by day 5 | Demo on ElevenLabs voice with our own control layer, database and audit, and say so openly |
| Agent invents a rate | KB answers only from retrieved passages; eval fails any unsourced number; say "let me connect you" when unsure |
| Judges try to trick it | Security test set rehearsed; show the refusal and its audit row live |

## Open questions

- Do UC3 teams get the AWS sandbox with Bedrock and ChatGPT credits, like UC1?
- Is a real phone number allowed in the demo, or only a browser call?
- Team size and who owns which lead role.

## Sources

- [Sarvam pricing](https://docs.sarvam.ai/api/getting-started/pricing) · [Sarvam Pipecat production guide](https://docs.sarvam.ai/api/integration/pipecat-production-guide) · [Bulbul v4 Flash](https://sarvam.ai/apis/text-to-speech)
- [Deepgram pricing](https://deepgram.com/pricing)
- [GPT-5.6 Luna model page](https://developers.openai.com/api/docs/models/gpt-5.6-luna) · [LiveKit LLM latency benchmark](https://livekit.com/benchmarks/latency) · [Gemini 3.5 Flash-Lite analysis](https://artificialanalysis.ai/models/gemini-3-5-flash-lite)
- [Pipecat Plivo serializer](https://docs.pipecat.ai/server/services/serializers/plivo) · [Pipecat Exotel serializer](https://docs.pipecat.ai/api-reference/server/services/serializers/exotel) · [Plivo for Pipecat (India rates)](https://www.plivo.com/pipecat/)
- [LiveKit vs Pipecat](https://livekit.com/field-guides/guide/livekit-vs-pipecat) · [Daily voice LLM benchmark](https://www.daily.co/blog/benchmarking-llms-for-voice-agent-use-cases/) · [Coval lowest-latency stack](https://www.coval.ai/blog/lowest-latency-voice-ai-stack)
