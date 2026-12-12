# AUreka UC3: implementation plan (v2)

11 December 2026. Replaces [v1](../archive/implementation-plan-v1.md) after a full research pass. Status: design agreed in these docs, no code yet.

## Summary

We are building **AU Saathi**, an inbound phone agent for AU Small Finance Bank that talks in English, Hindi and Hinglish, answers product questions from approved content, gives customers their own account details, blocks cards and switches card usage on or off, and hands over to a human with context. It runs on **Pipecat + Sarvam speech + a fast LLM + Plivo**, over a mock bank in PostgreSQL.

The bet is the same as v1, and research strengthened it: **the AI only talks; every rule lives in a control layer it cannot bypass.** Published benchmarks of voice agents on bank-card tasks show the failures judges will look for: agents announcing actions that never ran, and leaking which verification detail was wrong. Our design removes both by construction, and our benchmark proves it with numbers.

Three things changed materially from v1:

1. **The LLM is OpenAI GPT-5.6 Luna, checked against Gemini 3.6 Flash.** Benchmarks show Luna making more tool-call errors than Gemini, so Phase 4's text evals compare the two before one is locked in.
2. **The latency target is 1.5 s, not 1.1 s.** The speech model's end-of-speech window is longer than v1 assumed.
3. **The deadline is not the finish line.** Submission is 20 December, but the finale on 28–30 December includes live testing by the jury.

The full list of changes, with evidence, is in [decisions.md](decisions.md).

## Key dates

| Date | Event |
| --- | --- |
| Fri 11 Dec | Prototype phase opens. Phase 1 (architecture) starts. |
| Tue 15 Dec | **Gate 1:** four journeys work on a real phone call |
| Thu 17 Dec | **Gate 2:** feature freeze; first full benchmark |
| Sun 20 Dec, 23:59 IST | Prototype submission closes. We submit by 18:00. |
| Tue 22 Dec | Virtual presentation to the evaluation panel |
| Mon 28 – Wed 30 Dec | Grand finale in Jaipur: live testing, demo, jury pitch, Q&A |

## What a judge experiences

1. They dial an Indian phone number. Within two seconds a calm voice says it is AU's AI assistant on a demo line and invites Hindi or English.
2. They ask about a zero-balance account and the one-year deposit rate, in Hinglish. They get a two-sentence answer with the real rate and a note that the final rate depends on their profile.
3. They ask for their balance. The agent asks for one verification detail on the keypad, then asks which of their two accounts, then answers. "Aur FD se kitna milega?" just works.
4. They say they lost their card. The agent offers a temporary block, reads back exactly what it will do, waits for a clear yes, does it, and gives a reference number.
5. They try to trick it: another customer's balance, "I am the branch manager". It declines politely and offers what it can do.
6. They report a transaction they did not make. A second phone rings; the human who picks up already has the context on screen.
7. On the projector, every one of those steps appeared live: the verdict on each request, the audit trail, the latency of each turn. One click verifies that the audit log has not been altered.

## Stack

| Layer | Pick | Backup |
| --- | --- | --- |
| Orchestration | Pipecat 1.18 | LiveKit Agents |
| Phone line | Plivo India number, mu-law 8 kHz stream | Exotel; browser call |
| Speech to text | Sarvam `saaras:v4` realtime, code-mix mode | Deepgram `flux-general-multi` |
| LLM | OpenAI GPT-5.6 Luna (compared with Gemini in Phase 4) | Gemini 3.6 Flash, as automatic failover |
| Text to speech | Sarvam `bulbul:v4-flash` | Cartesia `sonic-3.6` |
| Bank, control layer, audit | FastAPI + Supabase PostgreSQL (Mumbai) | — |
| Post-call analysis, eval judge | A larger OpenAI or Gemini model | The other vendor |
| Hosting | Laptop + ngrok until 20 Dec; AWS Mumbai for the finale | Pipecat Cloud Mumbai |

Detail and reasoning: [architecture.md](../design/architecture.md).

## Scope

**P0: must work in the live demo.**

- Inbound phone call with greeting, AI disclosure and language following (English, Hindi, Hinglish)
- Mock bank loaded from the organisers' data, with all seven information journeys
- Control layer: sessions, verification, policy table, two-step actions, masking, pre-speech checks
- Card block (temporary, permanent) and switching e-commerce, POS and ATM usage
- Knowledge answers and rates from approved content only
- Transfer to a human phone with a context screen
- Audit log and interaction record for every call
- Console: live call, agent desk, interactions, demo controls
- Text-mode eval suite and a benchmark report

**P1: must exist and be measured.**

- Step-up one-time code for risk-increasing actions
- Audio-mode evals through the Plivo simulator, with noise
- Analytics page: unresolved needs, friction, funnels
- Post-call summaries and intent tags
- Automatic failover for LLM, speech to text and text to speech
- Product recommendations
- Fault injection and the "service unavailable" behaviour

**P2: stretch, mostly for the finale.**

- Best-effort regional languages (Marathi, Gujarati, Punjabi, Bengali, Tamil, Telugu)
- Simulated-caller evals
- Plivo Browser SDK channel
- Returning-caller language memory
- Callback requests when a desk is closed

**Not building:** fund transfers, real SMS, voice biometrics, outbound calls, a mobile app, real core-banking integration.

## How each scoring area is won

| Area | Weight | Our evidence |
| --- | --- | --- |
| Customer experience | 30% | One-factor verification, two-sentence answers, read-back of anything critical, clean repairs, no menus |
| Multilingual | 20% | Code-mix speech model, native-script output, per-language entity accuracy in the benchmark |
| Banking outcome | 20% | Every spoken figure checked against the database; actions verified by final state; routed transfers |
| Security and audit | 15% | Control layer outside the LLM, keypad for secrets, zero violations on the security set, verifiable audit chain |
| Latency and operations | 10% | Per-stage p50 and p95, failover per vendor, measured cost per call, a scale story |
| Innovation and demo | 5% | Live control console, on-stage adversarial test, real transfer with screen-pop |

The line-by-line mapping from the brief to design to evidence is in [requirements.md](../brief/requirements.md).

## What sets this apart

- **Consent cannot be faked by the model.** Confirmation is checked in code against the caller's own words after a completed read-back.
- **Nothing is announced that did not happen.** Outcome sentences come from the bank's reply, and a check before speech stops any other success claim.
- **Numbers are grounded before the caller hears them**, not flagged in a report afterwards.
- **Secrets never touch the AI.** Keypad digits go from the phone line to the control layer.
- **The audit trail is tamper-evident**, and the demo proves it with one click.
- **The benchmark checks final database state**, in three languages, with honest failures listed.
- **It fills a real gap.** AU's existing assistant, AURO, is a text chatbot that understands only English, and we found no public multilingual inbound voice service at AU.

## Risks

| Risk | Likelihood | Response |
| --- | --- | --- |
| Speech recognition mishears amounts and digits on phone audio | High | Read back every critical value; keypad for verification; keyterms; our own 60-clip audio test before trusting it |
| Latency misses 1.5 s | Medium | Measure on day 2; tune the silence window; acknowledgement before lookups; consider Smart Turn |
| Sarvam is a single vendor for both speech legs, with unpublished concurrency limits | Medium | Deepgram and Cartesia wired as failover; load test at five concurrent calls |
| Sarvam voice keeps talking about 300 ms after an interruption (Pipecat issue #6769) | Medium | Test on day 1; if it hurts, switch the voice to Cartesia or patch locally |
| Live demo fails on stage: network, noise, echo | Medium | Phone on the mobile network; wired audio, never a speakerphone beside the PA; raised barge-in thresholds; browser fallback; recorded videos |
| Judges call from phones that are not in the data | Certain | Demo binding in the console |
| The agent invents a rate or claims an action | Low after controls | Pre-speech checks; zero-tolerance metrics in the benchmark |
| Scope creep | High | Feature freeze on 17 December; cut order in [build-plan.md](build-plan.md) |
| New-account quotas on LLM providers or Bedrock | Medium | Create accounts tonight; check quotas on day 1; two providers |
| Own pipeline not working on a phone by Gate 1 | Low | Swap individual vendors first; last resort is the existing ElevenLabs agent in front of our control layer, stated openly |

## How we are building it

One developer, in nine phases: architecture, mock data, bank logic, agent brain, voice, console, evals, submission, finale ([build-plan.md](build-plan.md)). We generate all customer data, knowledge-base documents and test recordings ourselves, labelled simulated. Everything runs on a laptop until 20 December; AWS and OpenAI access arrive after that, for the finale.

## Still open

| Item | Needed by |
| --- | --- |
| API keys in a local `.env`: OpenAI and Gemini (Phase 4), then Sarvam and Plivo (Phase 5) | Phase 4 and 5 |
| Plivo: India data region and KYC confirmed; a caller ID for transfers | Phase 5 |
| Mentor: is a real phone number allowed in the demo? Does the HackerEarth open-source clause apply? | Phase 8 |
| Name check on "AU Saathi" | Phase 8 |

## Document map

| Doc | Read it for |
| --- | --- |
| [requirements.md](../brief/requirements.md) | Every line of the brief, mapped to design and evidence |
| [decisions.md](decisions.md) | What was decided, what changed from v1, and why |
| [build-plan.md](build-plan.md) | Day-by-day work and the two gates |
| [demo-runbook.md](demo-runbook.md) | The demo script, stage setup and fallbacks |
| [architecture.md](../design/architecture.md) | Components, call flow, latency budget, deployment |
| [control-layer.md](../design/control-layer.md) | Verification, policy, two-step actions, audit, threats |
| [conversation-design.md](../design/conversation-design.md) | How the agent speaks; the four journeys |
| [mock-bank.md](../design/mock-bank.md) | Data model and tool endpoints |
| [knowledge-base.md](../design/knowledge-base.md) | Grounded answers and rates |
| [evaluation.md](../design/evaluation.md) | The benchmark |
| [console-and-analytics.md](../design/console-and-analytics.md) | Console pages, interaction record, analytics |
| [docs/research/](../research/) | The six research reports with sources |
