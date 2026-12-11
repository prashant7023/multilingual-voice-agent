# Ops console and analytics

The console is how judges see what the voice cannot show: the control decisions, the audit trail and the numbers. It covers Task 6 of the brief (escalation context, interaction records, reporting) and most of the 5% for demonstration quality.

Everything on it is labelled "SIMULATED data".

## Pages

| Page | Shows | Priority |
| --- | --- | --- |
| **Live call** | The call in progress, as it happens | P0 |
| **Agent desk** | Transferred calls with their context packets | P0 |
| **Interactions** | Every past call, with its full record | P0 |
| **Analytics** | Unresolved needs, friction, outcomes, latency, cost | P1 |
| **Demo controls** | Bind a phone number to a customer, reset data, inject faults, view simulated SMS | P0 |

### Live call

The page to project during the demo, next to the phone.

- **Transcript**, both sides, with the detected language of each turn. Sensitive digits appear redacted.
- **State strip:** auth level (L0 to L3), reply language, pending action and its countdown.
- **Decision feed:** each tool request with the control layer's verdict and reason, colour-coded for allow, refuse and needs-verification.
- **Latency bar per turn:** end-of-speech, transcript, LLM, tool, voice.
- **Guard events:** any sentence a pre-speech check stopped, and why.

Updates arrive over server-sent events from the bank service, fed by audit events as they are written.

### Agent desk

What the human sees when a transfer rings their phone.

- The context packet from [conversation-design.md](conversation-design.md): verification status, intent, captured details, actions already taken, reason code, summary, language.
- The last few transcript turns.
- Buttons to mark the handoff accepted and resolved, which close the loop in the interaction record.

### Interactions

- A filterable list: date, language, intents, disposition, auth level reached, escalated or not, duration.
- A detail view with the interaction record, the transcript, the event timeline and a **Verify audit chain** button that recomputes the hashes and shows the result.

### Demo controls

- **Bind phone:** map a judge's phone number to a chosen synthetic customer for 30 minutes. Logged as a simulated registration.
- **Simulated SMS inbox:** confirmations and one-time codes.
- **Fault injection:** make the next bank call slow, fail or time out.
- **Reset:** restore the database to the loaded state.

## The interaction record

One row per call, written by the control layer during the call and completed by the post-call worker.

| Group | Fields |
| --- | --- |
| Identity | Interaction ID, call ID, channel, masked caller number, customer (if recognised) |
| Time | Start, end, duration, time to first response |
| Language | Languages used, switches, final reply language |
| Verification | Level reached, method, attempts, lockout |
| Intents | Each recognised intent with its outcome: answered, completed, refused, clarified, transferred, unresolved |
| Actions | Each prepared action, its confirmation evidence, result and reference number |
| Escalation | Whether, reason code, department, planned or forced, handoff accepted |
| Disposition | `answered`, `completed`, `transferred` or `abandoned` |
| Quality | Clarifications, repairs, barge-ins, guard blocks, tool errors, friction score |
| Performance | Latency p50 and p95 for the call, per-stage averages, estimated cost |
| Summary | Two sentences, written after the call |

## Post-call worker

Runs after each call ends, off the live path, using the stronger background model.

1. Writes the two-sentence summary.
2. Tags intents from a fixed list, plus a free-text label for anything outside it.
3. Marks each intent resolved or unresolved.
4. Flags the call for review if it had a guard block, a refusal or a forced escalation.

The worker reads the redacted transcript only.

## Analytics

The brief asks for analytics "that surface unresolved needs and high-friction journeys". Those are the two headline panels.

### Unresolved needs

Requests the agent could not complete: out-of-scope intents, knowledge-base questions with no approved answer, and calls that ended without resolution.

- Grouped by intent label, with counts and example utterances.
- Split into **"no content"** (the knowledge base has no answer), **"no capability"** (there is no tool for it) and **"failed"** (it should have worked).

This tells the bank what to add next, which is the practical value of the report.

### High-friction journeys

A friction score per call, then averaged per journey:

| Signal | Weight |
| --- | --- |
| Each clarification beyond the first | 1 |
| Each repair ("didn't catch that") | 2 |
| Each failed verification attempt | 2 |
| Each turn slower than 2.5 s | 1 |
| Caller repeats the same information | 2 |
| Forced escalation | 3 |
| Abandoned call | 4 |

The panel ranks journeys by average friction and shows where in the journey the friction happens, for example "card block: 40% of friction is at verification".

### Supporting panels

| Panel | Measures |
| --- | --- |
| Outcomes | Resolution rate, containment rate (kept separate: a contained call is not always a resolved one), disposition mix |
| Escalations | By reason code and department; planned versus forced |
| Verification funnel | Challenged → passed first try → passed after retry → locked out |
| Actions | Prepared → confirmed → executed; expiry and decline rates |
| Language | Mix, switches mid-call, per-language resolution |
| Latency | p50 and p95 by stage, by day |
| Cost | Average per call and per minute, split by component |
| Controls | Refusals by reason, guard blocks by type, audit-chain status |

All panels are SQL views over `interactions` and `audit_events`, so the reporting database is the same PostgreSQL instance. Eval runs populate it too, flagged as synthetic traffic, so the analytics page has real volume to show on demo day.

## Build notes

- A small React single-page app served by the bank service. No separate backend.
- Read-only database role for the console API, apart from the demo controls.
- A simple shared password for the hackathon; role-based access is a stated production gap.
- Charts follow one consistent palette, readable on a projector.
