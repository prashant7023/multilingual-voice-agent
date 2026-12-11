# Bank service

**Mock AU Core Banking (SIMULATED)**, the control layer in front of it, the knowledge service and the console API. One FastAPI application, PostgreSQL behind it.

Design: [control-layer.md](../../docs/design/control-layer.md), [mock-bank.md](../../docs/design/mock-bank.md), [knowledge-base.md](../../docs/design/knowledge-base.md).

## Modules (planned)

| Module | Responsibility | May talk to |
| --- | --- | --- |
| `core/` | Customer data and card state. Internal only; no route is exposed outside the service. | Database (bank role) |
| `control/` | Sessions, verification, policy table, two-step actions, masking, result envelope | `core/`, `audit/`, database (control role) |
| `audit/` | Append-only event log with hash chain; interaction records; verify endpoint | Database (insert-only audit role) |
| `knowledge/` | Rates table, approved passages, product features | Files built from `kb/source/` |
| `telephony/` | Plivo transfer call, routing table, handoff packets | Plivo API |
| `console_api/` | Read-only views, server-sent events, demo controls | Database (read role) |
| `worker/` | Post-call summary, intent tags, resolved flags | Background model |

## Interfaces

- `POST /tools/{tool_name}`: called by the agent service with a per-call credential and the call ID. Returns the standard result envelope.
- `POST /session/start`, `POST /session/end`: called by the agent's telephony code with the caller number and call ID.
- `POST /session/keypad`: keypad digits from the agent's keypad router.
- `GET /console/...`: console pages and event stream.

## First tasks

See Day 1 and Day 2, track A, in the [build plan](../../docs/plan/build-plan.md). The loader comes first and needs the Excel file in `data/raw/`.
