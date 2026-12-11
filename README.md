# AU Saathi: multilingual inbound voice agent

Prototype for the AUreka hackathon, Use Case 3: an AI phone agent for AU Small Finance Bank that speaks English, Hindi and Hinglish, answers product questions from approved content, gives customers their own account details, blocks cards and switches card usage after verification and explicit confirmation, transfers to a human with context, and records every interaction for audit.

**All bank data here is synthetic. The banking back end is "Mock AU Core Banking (SIMULATED)". Nothing connects to a real bank system.**

## Status

Design complete, no code yet. Start with the [implementation plan](docs/plan/implementation-plan.md).

| Date | Milestone |
| --- | --- |
| 14 Dec 2026 | Gate 1: four journeys on a real phone call |
| 17 Dec 2026 | Gate 2: feature freeze, first full benchmark |
| 20 Dec 2026 | Prototype submission (23:59 IST) |
| 22 Dec 2026 | Virtual presentation |
| 28–30 Dec 2026 | Grand finale, Jaipur |

## The idea in one paragraph

The AI only talks. It asks for tools by name; a control layer in ordinary server code decides who the caller is, what they may see and whether an action runs. The LLM never holds a token, a customer ID or a full account number. Confirmation is checked against the caller's own words, outcome sentences come from the bank's reply, and every decision is written to a tamper-evident audit log before anything executes.

## Repository layout

```
docs/
  brief/        The organisers' brief and our requirements traceability
  plan/         Implementation plan, decisions, build plan, demo runbook
  design/       Architecture, control layer, conversation, bank, knowledge, evals, console
  research/     Six research reports with sources (11 Dec 2026)
  archive/      The v1 plan
services/
  bank/         Mock AU Core Banking (SIMULATED) + control layer + knowledge service (FastAPI)
  agent/        Voice agent (Pipecat): phone line, speech, LLM, pipeline checks
  console/      Ops console: live call, agent desk, interactions, analytics
evals/          Benchmark: cases, runners, audio, reports
data/raw/       Organisers' Excel data, as received
kb/source/      Organisers' knowledge-base documents, as received
infra/          Docker Compose, TLS, deployment
scripts/        Reset, load, and one-off tools
```

## Reading order

1. [Requirements](docs/brief/requirements.md): what the brief asks for, line by line
2. [Implementation plan](docs/plan/implementation-plan.md): what we are building and what is still needed
3. [Decisions](docs/plan/decisions.md): what changed from v1 and why
4. [Architecture](docs/design/architecture.md) and [control layer](docs/design/control-layer.md)
5. [Build plan](docs/plan/build-plan.md): what happens each day

## Stack

Pipecat 1.18 · Plivo (India, mu-law 8 kHz) · Sarvam Saaras v4 and Bulbul v4 Flash · Claude Haiku 5.5 or GPT-5.6 Luna (decided by a bake-off) · FastAPI · Supabase PostgreSQL (Mumbai).

## Running it

Phase 1 (architecture) is in place: both services boot and the pipeline builds, but the logic is stubbed.

```bash
python -m pip install --user uv        # once
python -m uv sync --all-packages       # install everything
cp .env.example .env                   # then fill in the Supabase URLs
python -m uv run poe check             # lint + unit tests (no keys or database needed)
python -m uv run poe db-migrate        # create the schema in Supabase
python -m uv run poe bank              # bank service on :8001
python -m uv run poe agent             # agent service on :8000
```

`python -m uv run poe --help` lists every task.

## Simulated elements

| Element | Note |
| --- | --- |
| Bank data | The organisers' 100 synthetic customers and 1,742 transactions |
| Core banking | A mock service; no real system is contacted |
| Date of birth, card block status | Added by us for verification and card actions; generated, not real |
| One-time codes and SMS | Shown in the console; nothing is sent |
| Human agent desk | A team member's phone and a console page |
