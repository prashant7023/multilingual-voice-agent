# Ops console

A small React single-page app, served by the bank service, that shows what the voice cannot: control decisions, the audit trail, handoff context and analytics. Everything on it is labelled as simulated data.

Design: [console-and-analytics.md](../../docs/design/console-and-analytics.md).

## Run it

| Command | What it does |
| --- | --- |
| `uv run poe console-build` | Installs and builds the app into `dist/` (needs Node 20+) |
| `uv run poe phone` or `uv run poe voice` | Serves the bank, the console API and the app on http://127.0.0.1:8001/app/ |
| `uv run poe console-dev` | Hot-reload development on http://localhost:5173/app/ (proxies the API to :8001) |

With `CONSOLE_PASSWORD` set, the app shows a sign-in page; without it, it only answers on this machine.

## Pages

| Page | Shows |
| --- | --- |
| Live call | Transcript as it happens (large type for projection), verification ladder L0 to L3, reply language, pending read-back, transfer, control decisions, time to reply per turn against the 2.5 s friction line. Jumps to each new call |
| Agent desk | Transfers with the summary, verification, actions already done, last lines before the transfer; Accept and Mark resolved |
| Calls | Filterable list; each call's record, transcript, numbered decision trail and **Verify audit chain** |
| Analytics | Tiles (calls, resolved, kept with the agent, reply times) and panels for outcomes, verification, card actions, transfers, languages, refusals and checks, speed. Unresolved needs and friction say "not measured yet" |
| Demo controls | Link a phone to a demo customer, simulated SMS inbox, fault injection, how to reset the data |

## Notes

- Data comes from the bank service's `/console` API and a server-sent event stream.
- The live call page is projected during the demo: large type, high contrast, colour-coded verdicts.
- A shared password protects it for the hackathon.

## Backend API (built 14 Dec)

Served by the bank service. During `poe phone` or `poe voice`: http://127.0.0.1:8001. Auth: header `x-console-password`, or the cookie from `POST /console/login`; with no `CONSOLE_PASSWORD` set, localhost only.

| Method and path | Returns |
| --- | --- |
| `POST /console/login` `{password}` | Sets the console cookie |
| `GET /console/live-calls` | Calls in progress (started in the last 30 minutes, not ended) |
| `GET /console/live?interaction_id=` | Server-sent events: `event` (audit), `turn` (transcript line), `handoff` |
| `GET /console/interactions?traffic=real\|eval\|all&disposition=&channel=&limit=` | Call list, newest first |
| `GET /console/interactions/{id}` | Record, transcript, event timeline, handoffs |
| `POST /console/interactions/{id}/verify` | Recomputes the audit hash chain |
| `GET /console/handoffs?status=&traffic=` | Transferred calls with context packet and last 6 lines |
| `POST /console/handoffs/{id}` `{status: accepted\|resolved}` | Agent desk buttons |
| `GET /console/analytics` and `/console/analytics/{panel}?traffic=&days=` | Panels: outcomes, escalations, verification, actions, language, latency, controls |
| `GET/POST /demo/bindings`, `POST /demo/bindings/remove` | Link a phone to a demo customer |
| `GET /demo/sms?cif_id=` | Simulated SMS inbox |
| `POST/DELETE /demo/faults` | Fault injection |

Not built yet: data reset from the console (`/demo/reset` still says to run `poe data-load`), unresolved-needs and friction panels (need the post-call worker).

## First tasks

See Day 3 and Day 4, track E, in the [build plan](../../docs/plan/build-plan.md).
