# Build plan

One developer, in phases. Each phase ends with a check that must pass before the next one starts. API keys are not needed until Phase 4, so the first three phases cost nothing.

Design details are in [docs/design/](../design/); reasoning is in [decisions.md](decisions.md).

## Constraints

- **Solo.** No parallel tracks. The cut order below applies early.
- **We generate all data.** The organisers provide no customer data, knowledge-base documents or recordings. Phase 2 builds them, labelled simulated.
- **Self-funded until 20 December.** Everything runs on the laptop, reachable by Plivo through ngrok. AWS and OpenAI access arrive after 20 December, for the finale.

## Phases

```mermaid
flowchart LR
  P1[1 Architecture] --> P2[2 Mock data and KB] --> P3[3 Bank and control logic]
  P3 --> P4[4 Agent brain, text mode] --> P5[5 Voice: browser then phone]
  P5 --> G1{{Gate 1: four journeys on a phone}}
  G1 --> P6[6 Console] --> P7[7 Evals and benchmark]
  P7 --> G2{{Gate 2: freeze}} --> P8[8 Submission]
  P8 --> P9[9 Finale: AWS deploy, hardening]
```

| Phase | Target dates | Builds | Keys needed | Done when |
| --- | --- | --- | --- | --- |
| **1. Architecture** | 11–12 Dec | Repo layout, shared contracts, service skeletons, database schema and roles, policy table, task runner, tests | Supabase project (free) | `poe check` passes: lint, tests, both services boot, Pipecat pipeline builds; `poe db-migrate` applies the schema to Supabase |
| **2. Mock data and KB** | 12 Dec | Generator for 100 customers, 1,742 transactions, card mapping and data dictionary (Excel + loader); four mock KB documents and a rates sheet | None | Database loads from the generated Excel; row counts match the brief; KB built into rates, passages and products |
| **3. Bank and control logic** | 12–13 Dec | All tools, verification, policy checks, two-step actions, masking, audit chain, fault injection | None | Every tool works over HTTP; unit tests cover each control rule; audit chain verifies |
| **4. Agent brain, text mode** | 13–14 Dec | System prompt, tool wiring, pre-speech checks, input redaction, language tracker, a text chat CLI, first 40 text-mode eval cases | One LLM key | The four journeys pass in text mode in three languages |
| **5. Voice** | 14–15 Dec | Pipecat pipeline on the browser client, then Plivo inbound, keypad, transfer, turn-taking, latency logging | Sarvam, Plivo | **Gate 1:** four journeys on a real phone call |
| **6. Console** | 16 Dec | Live call, agent desk, interactions with chain verify, demo controls | — | A call appears live; a transfer shows its packet |
| **7. Evals and benchmark** | 16–17 Dec | Case generators, Hindi number parser, Plivo simulator, audio clips, report generator; fix top failures | Same | **Gate 2:** zero violations, p50 latency measured, report generated |
| **8. Submission** | 18–20 Dec | Analytics page if time, README, backup videos, packaging, rehearsal | — | Submitted by 18:00 IST on 20 Dec |
| **9. Finale** | 21–30 Dec | Pitch deck, AWS Mumbai deployment, OpenAI as a second LLM, more speakers, regional languages, stage kit | AWS, OpenAI (provided) | Judges can call it from their own phones |

## Phase 1 in detail: architecture

What "architecture" means here: every component exists with its real interfaces, wiring and data model, so later phases only fill in logic.

| Item | Location |
| --- | --- |
| Python workspace (uv), lint, type check, tests, task runner | `pyproject.toml` |
| Shared contracts: auth levels, tool names, result envelope, event types, departments | `packages/shared` |
| Bank service: app factory, config, database access, module layout, tool router, session and console routes | `services/bank` |
| Database schema and least-privilege roles | `services/bank/migrations` |
| Policy table | `services/bank/src/aus_bank/control/policy.yaml` |
| Agent service: Plivo endpoints, pipeline builder, processors, bank client, prompt file | `services/agent` |
| Eval package layout | `evals` |
| Mock data generator package layout | `tools/mockdata` |
| Supabase connection (session pooler, TLS) and migration runner | `services/bank/src/aus_bank/db` |

Logic inside the modules is stubbed with clear signatures and filled in from Phase 3.

## Running costs before 20 December

Estimates at list prices, for development and evals:

| Item | Assumption | Approximate cost |
| --- | --- | --- |
| Plivo | Existing account; one number for a month, about 200 test minutes | ₹300 |
| Sarvam | ₹100 free credit, then about 400 minutes of speech and 500,000 characters of voice | ₹1,200 |
| LLM for the agent (GPT-5.6 Luna; Gemini free tier for casual testing) | Thousands of eval conversations, mostly cached input | ₹1,500–2,500 |
| LLM for judging and summaries (a larger model, batch) | A few hundred judged cases | ₹500 |
| Hosting | Laptop and ngrok's free tier | ₹0 |
| Database | Supabase free tier (pauses after a week without activity; resume from the dashboard) | ₹0 |
| **Total** | | **about ₹3,000–4,000** |

How we keep it there:

- Text-mode evals by default; audio-mode runs nightly on a subset.
- Synthetic caller audio is generated once and cached in `evals/audio/clips/`.
- Prompt caching on every LLM call.
- Budget caps set in each vendor console on day one of Phase 4.

## LLM choice under these constraints

No Anthropic access, so the agent runs on OpenAI GPT-5.6 Luna, with Gemini 3.6 Flash as the second option ([decisions.md](decisions.md), decision 50). Phase 4 runs the same text-mode evals on both and keeps the one with fewer tool errors; the other becomes the automatic failover. Until 20 December that needs a small paid OpenAI balance and a free Gemini key; OpenAI access is provided after that.

## Cut order

If a phase overruns, cut from the top. Decide at each gate, not on the last night.

1. Regional languages
2. Simulated-caller evals
3. Plivo Browser SDK channel (the built-in browser client stays as the fallback)
4. Analytics page (keep the SQL views and show them in the report)
5. Step-up one-time code (risk-increasing actions become a transfer)
6. Post-call worker (write the summary at transfer time only)
7. Audio-mode evals beyond a small set of our own recordings

**Never cut:** control-layer checks, the audit log, the four journeys on a real phone, text-mode evals, and a benchmark report with failures and limitations.

## Working rules

- A feature is done when its eval passes, not when it works once.
- Every bug found by voice becomes a text-mode case first, then gets fixed.
- No change merges if a security metric drops from its target.
- Keep the system prompt and tool definitions stable; the prompt cache and the evals both depend on it.
- Decisions that change go into [decisions.md](decisions.md) as a new row.
