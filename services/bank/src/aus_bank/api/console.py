"""Console API: past and live calls, the agent desk, analytics, and the live feed.

Everything here is read from the database in masked form: masked caller numbers, redacted
transcripts, masked tool arguments. Hashes stay in the database; the console asks the server
to verify a chain rather than verifying it itself.

The browser cannot put a header on an EventSource request, so console access also accepts the
cookie set by POST /console/login.
"""

import asyncio
import hmac
import json
from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from aus_bank.api.deps import (
    CONSOLE_COOKIE,
    DbDep,
    LiveDep,
    SettingsDep,
    require_console_access,
)
from aus_bank.audit.chain import HASHED_FIELDS, verify_chain
from aus_bank.live import EVENT_FIELDS, event_view

router = APIRouter(
    prefix="/console", tags=["console"], dependencies=[Depends(require_console_access)]
)
login_router = APIRouter(prefix="/console", tags=["console"])

Traffic = Literal["real", "eval", "all"]
_SYNTHETIC: dict[str, bool | None] = {"real": False, "eval": True, "all": None}

LIVE_WINDOW = "interval '30 minutes'"  # a call with no end older than this was abandoned
KEEPALIVE_SECONDS = 15.0


def _row(r: Any) -> dict[str, Any]:
    out = {}
    for k, v in dict(r).items():
        if isinstance(v, str) and k in (
            "escalation",
            "latency",
            "quality",
            "intents",
            "actions",
            "packet",
            "args_masked",
            "result_summary",
            "stage_ms",
        ):
            v = json.loads(v)  # fmt: skip
        elif hasattr(v, "isoformat"):
            v = v.isoformat()
        out[k] = v
    return out


# --- login ---------------------------------------------------------------------------


class LoginRequest(BaseModel):
    password: str


@login_router.post("/login", status_code=status.HTTP_204_NO_CONTENT)
async def login(body: LoginRequest, response: Response, settings: SettingsDep) -> None:
    expected = settings.console_password.get_secret_value()
    if not expected or not hmac.compare_digest(body.password, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong password")
    response.set_cookie(CONSOLE_COOKIE, body.password, httponly=True, samesite="strict",
                        secure=False, max_age=12 * 3600)  # fmt: skip


# --- interactions ----------------------------------------------------------------------

LIST_SQL = f"""
SELECT i.interaction_id, i.channel, i.caller_masked, i.cif_id, i.synthetic, i.started_at,
       i.ended_at, i.disposition, i.languages, i.auth_level_max, i.auth_method,
       i.first_response_ms, i.escalation, i.latency,
       round(extract(epoch FROM coalesce(i.ended_at, now()) - i.started_at))::int AS duration_s,
       (i.ended_at IS NULL AND i.started_at > now() - {LIVE_WINDOW}) AS live,
       (SELECT count(*) FROM audit.turns t WHERE t.interaction_id = i.interaction_id) AS turns
FROM audit.interactions i
WHERE ($1::boolean IS NULL OR i.synthetic = $1)
  AND ($2::text IS NULL OR i.disposition = $2)
  AND ($3::text IS NULL OR i.channel = $3)
ORDER BY i.started_at DESC
LIMIT $4
"""


@router.get("/interactions")
async def list_interactions(
    db: DbDep,
    traffic: Traffic = "real",
    disposition: str | None = None,
    channel: str | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
) -> list[dict]:
    """Newest first. `traffic`: real calls (default), eval runs, or all."""
    async with db.acquire() as conn:
        rows = await conn.fetch(LIST_SQL, _SYNTHETIC[traffic], disposition, channel, limit)
    return [_row(r) for r in rows]


LIVE_SQL = LIST_SQL.replace(
    "ORDER BY", f"AND i.ended_at IS NULL AND i.started_at > now() - {LIVE_WINDOW} ORDER BY"
)
ONE_SQL = LIST_SQL.replace("WHERE ($1", "WHERE i.interaction_id = $5 AND ($1")


@router.get("/live-calls")
async def live_calls(db: DbDep) -> list[dict]:
    async with db.acquire() as conn:
        rows = await conn.fetch(LIVE_SQL, None, None, None, 20)
    return [_row(r) for r in rows]


@router.get("/interactions/{interaction_id}")
async def get_interaction(interaction_id: str, db: DbDep) -> dict:
    """The full record: interaction row, transcript, event timeline and any handoff."""
    async with db.acquire() as conn:
        record = await load_interaction(conn, interaction_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such interaction")
    return record


async def load_interaction(conn: Any, interaction_id: str) -> dict | None:
    """One call's record in the console's masked form; also read by the public demo page
    for its own call."""
    record = await conn.fetchrow(ONE_SQL, None, None, None, 1, interaction_id)
    if record is None:
        return None
    turns = await conn.fetch(
        "SELECT seq, ts, speaker, text_redacted AS text, language, stage_ms"
        " FROM audit.turns WHERE interaction_id = $1 ORDER BY seq",
        interaction_id,
    )
    events = await conn.fetch(
        f"SELECT {', '.join(EVENT_FIELDS)} FROM audit.events"
        " WHERE interaction_id = $1 ORDER BY seq",
        interaction_id,
    )
    handoffs = await conn.fetch(
        "SELECT handoff_id::text, department, reason, packet, status, created_at,"
        " accepted_at, resolved_at FROM control.handoffs h"
        " JOIN audit.interactions i USING (call_id) WHERE i.interaction_id = $1"
        " ORDER BY h.created_at",
        interaction_id,
    )
    return {
        "interaction": _row(record),
        "turns": [_row(t) for t in turns],
        "events": [event_view(_row(e)) for e in events],
        "handoffs": [_row(h) for h in handoffs],
    }


@router.post("/interactions/{interaction_id}/verify")
async def verify_interaction_chain(interaction_id: str, request: Request, db: DbDep) -> dict:
    """Recompute every hash in the interaction's audit chain."""
    await request.app.state.audit.drain(interaction_id)
    async with db.acquire() as conn:
        rows = await conn.fetch(
            f"SELECT {', '.join(HASHED_FIELDS)}, prev_hash, hash FROM audit.events"
            " WHERE interaction_id = $1 ORDER BY seq",
            interaction_id,
        )
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no events for this interaction")
    events = []
    for r in rows:
        e = dict(r)
        for key in ("args_masked", "result_summary"):
            if isinstance(e[key], str):
                e[key] = json.loads(e[key])
        events.append(e)
    ok, bad = verify_chain(request.app.state.audit.salt, events)
    return {"interaction_id": interaction_id, "events": len(events), "intact": ok,
            "first_bad_seq": bad}  # fmt: skip


# --- agent desk --------------------------------------------------------------------------

HANDOFF_SQL = """
SELECT h.handoff_id::text, h.department, h.reason, h.packet, h.status, h.created_at,
       h.accepted_at, h.resolved_at, i.interaction_id, i.caller_masked, i.channel,
       i.languages, i.synthetic
FROM control.handoffs h JOIN audit.interactions i USING (call_id)
WHERE ($1::text IS NULL OR h.status = $1) AND ($2::boolean IS NULL OR i.synthetic = $2)
ORDER BY h.created_at DESC
LIMIT $3
"""


@router.get("/handoffs")
async def handoffs(
    db: DbDep,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    traffic: Traffic = "real",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[dict]:
    """Transferred calls, newest first, each with its context packet and last few turns."""
    async with db.acquire() as conn:
        rows = await conn.fetch(HANDOFF_SQL, status_filter, _SYNTHETIC[traffic], limit)
        out = []
        for r in rows:
            item = _row(r)
            turns = await conn.fetch(
                "SELECT speaker, text_redacted AS text, language FROM audit.turns"
                " WHERE interaction_id = $1 ORDER BY seq DESC LIMIT 6",
                r["interaction_id"],
            )
            item["last_turns"] = [dict(t) for t in reversed(turns)]
            out.append(item)
    return out


class HandoffUpdate(BaseModel):
    status: Literal["accepted", "resolved"]


@router.post("/handoffs/{handoff_id}")
async def update_handoff(handoff_id: str, body: HandoffUpdate, db: DbDep, live: LiveDep) -> dict:
    """The human marks the handoff accepted or resolved; the interaction record follows."""
    column = "accepted_at" if body.status == "accepted" else "resolved_at"
    async with db.acquire() as conn, conn.transaction():
        row = await conn.fetchrow(
            f"UPDATE control.handoffs SET status = $2, {column} = coalesce({column}, now())"
            " WHERE handoff_id::text = $1 RETURNING call_id",
            handoff_id, body.status,
        )  # fmt: skip
        if row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "no such handoff")
        interaction_id = await conn.fetchval(
            "UPDATE audit.interactions SET escalation = coalesce(escalation, '{}'::jsonb)"
            " || jsonb_build_object('handoff_status', $2::text) WHERE call_id = $1"
            " RETURNING interaction_id",
            row["call_id"], body.status,
        )  # fmt: skip
    live.publish({"kind": "handoff", "interaction_id": interaction_id,
                  "handoff_id": handoff_id, "status": body.status})  # fmt: skip
    return {"handoff_id": handoff_id, "status": body.status}


# --- live feed ---------------------------------------------------------------------------


@router.get("/live")
async def live_events(
    request: Request, live: LiveDep, interaction_id: str | None = None
) -> StreamingResponse:
    """Server-sent events: `event` (audit), `turn` (transcript line), `handoff`. Filter to
    one call with `interaction_id`. A comment line every 15 s keeps proxies from closing it."""

    def keep(item: dict) -> bool:
        return not interaction_id or item.get("interaction_id") == interaction_id

    return sse(request, live, keep)


def sse(request: Request, live: Any, keep: Callable[[dict], bool]) -> StreamingResponse:
    """The live feed as server-sent events, keeping only the items `keep` accepts."""

    async def stream():
        async with live.subscribe() as q:
            yield "retry: 2000\n\n"
            while not await request.is_disconnected():
                try:
                    item = await asyncio.wait_for(q.get(), KEEPALIVE_SECONDS)
                except TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                if not keep(item):
                    continue
                data = json.dumps(item, ensure_ascii=False, default=str)
                yield f"event: {item.get('kind', 'event')}\ndata: {data}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})  # fmt: skip


# --- analytics ---------------------------------------------------------------------------
# Each panel is one or two plain queries over real calls, eval runs or both (`traffic`).
# Unresolved needs and friction need the post-call worker.

PANELS: dict[str, dict[str, str]] = {
    "outcomes": {
        "dispositions": "SELECT coalesce(disposition, 'open') AS disposition, count(*) AS calls"
        " FROM audit.interactions i WHERE {where} GROUP BY 1 ORDER BY 2 DESC",
        "totals": "SELECT count(*) AS calls,"
        " count(*) FILTER (WHERE disposition IN ('answered', 'completed')) AS resolved,"
        " count(*) FILTER (WHERE disposition IS DISTINCT FROM 'transferred') AS contained"
        " FROM audit.interactions i WHERE {where}",
    },
    "escalations": {
        "by_department": "SELECT h.department, h.reason, h.status, count(*) AS calls"
        " FROM control.handoffs h JOIN audit.interactions i USING (call_id)"
        " WHERE {where} GROUP BY 1, 2, 3 ORDER BY 4 DESC",
    },
    "verification": {
        "funnel": "SELECT e.type, count(DISTINCT e.interaction_id) AS calls"
        " FROM audit.events e JOIN audit.interactions i USING (interaction_id)"
        " WHERE {where} AND e.type IN ('auth.challenged', 'auth.passed', 'auth.failed',"
        " 'auth.locked') GROUP BY 1",
        "levels": "SELECT auth_level_max AS level, count(*) AS calls FROM audit.interactions i"
        " WHERE {where} GROUP BY 1 ORDER BY 1",
    },
    "actions": {
        "funnel": "SELECT e.type, count(*) AS events"
        " FROM audit.events e JOIN audit.interactions i USING (interaction_id)"
        " WHERE {where} AND e.type IN ('action.prepared', 'confirmation.read_back',"
        " 'confirmation.received', 'action.executed', 'action.failed') GROUP BY 1",
    },
    "language": {
        "mix": "SELECT l AS language, count(*) AS calls FROM audit.interactions i,"
        " unnest(i.languages) AS l WHERE {where} GROUP BY 1 ORDER BY 2 DESC",
        "by_turn": "SELECT coalesce(t.language, 'unknown') AS language, count(*) AS turns"
        " FROM audit.turns t JOIN audit.interactions i USING (interaction_id)"
        " WHERE {where} AND t.speaker = 'caller' GROUP BY 1 ORDER BY 2 DESC",
    },
    "latency": {
        "first_response": "SELECT count(first_response_ms) AS calls,"
        " percentile_cont(0.5) WITHIN GROUP (ORDER BY first_response_ms) AS p50_ms,"
        " percentile_cont(0.95) WITHIN GROUP (ORDER BY first_response_ms) AS p95_ms"
        " FROM audit.interactions i WHERE {where} AND first_response_ms IS NOT NULL",
        "per_turn": "SELECT count(*) AS turns,"
        " percentile_cont(0.5) WITHIN GROUP (ORDER BY (t.stage_ms->>'user_to_bot')::float)"
        " AS p50_ms, percentile_cont(0.95) WITHIN GROUP"
        " (ORDER BY (t.stage_ms->>'user_to_bot')::float) AS p95_ms"
        " FROM audit.turns t JOIN audit.interactions i USING (interaction_id)"
        " WHERE {where} AND t.stage_ms ? 'user_to_bot'",
    },
    "controls": {
        "refusals": "SELECT e.reason, e.tool, count(*) AS events"
        " FROM audit.events e JOIN audit.interactions i USING (interaction_id)"
        " WHERE {where} AND e.type = 'policy.decided' AND e.decision <> 'allow'"
        " GROUP BY 1, 2 ORDER BY 3 DESC",
        "guard": "SELECT e.type, count(*) AS events"
        " FROM audit.events e JOIN audit.interactions i USING (interaction_id)"
        " WHERE {where} AND e.type IN ('guard.blocked', 'secret.redacted', 'error')"
        " GROUP BY 1",
    },
}


@router.get("/analytics")
async def analytics_panels() -> dict:
    return {"panels": sorted(PANELS)}


@router.get("/analytics/{panel}")
async def analytics(
    panel: str, db: DbDep, traffic: Traffic = "all", days: Annotated[int, Query(ge=1)] = 30
) -> dict:
    queries = PANELS.get(panel)
    if queries is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"panels: {', '.join(sorted(PANELS))}")
    where = (
        "($1::boolean IS NULL OR i.synthetic = $1)"
        " AND i.started_at > now() - make_interval(days => $2)"
    )
    synthetic = _SYNTHETIC[traffic]
    out: dict[str, Any] = {"panel": panel, "traffic": traffic, "days": days}
    async with db.acquire() as conn:
        for name, sql in queries.items():
            rows = await conn.fetch(sql.format(where=where), synthetic, days)
            out[name] = [_row(r) for r in rows]
    return out
