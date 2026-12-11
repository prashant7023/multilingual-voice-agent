# Ops console

A small React single-page app, served by the bank service, that shows what the voice cannot: control decisions, the audit trail, handoff context and analytics. Everything on it is labelled as simulated data.

Design: [console-and-analytics.md](../../docs/design/console-and-analytics.md).

## Pages (planned)

| Page | Priority | Purpose |
| --- | --- | --- |
| Live call | P0 | Transcript, auth level, decision feed, per-turn latency, guard events |
| Agent desk | P0 | Context packet for transferred calls |
| Interactions | P0 | Past calls, full record, timeline, **Verify audit chain** |
| Demo controls | P0 | Bind a phone to a customer, simulated SMS inbox, fault injection, reset |
| Analytics | P1 | Unresolved needs, friction by journey, funnels, latency, cost |

## Notes

- Data comes from the bank service's `/console` API and a server-sent event stream.
- The live call page is projected during the demo: large type, high contrast, colour-coded verdicts.
- A shared password protects it for the hackathon.

## First tasks

See Day 3 and Day 4, track E, in the [build plan](../../docs/plan/build-plan.md).
