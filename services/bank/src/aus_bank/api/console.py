"""Console API. Chain verification is live; the other pages arrive in Phase 6."""

import json

from fastapi import APIRouter, Depends, HTTPException, Request, status

from aus_bank.api.deps import DbDep, require_console_access
from aus_bank.audit.chain import HASHED_FIELDS, verify_chain

router = APIRouter(
    prefix="/console", tags=["console"], dependencies=[Depends(require_console_access)]
)

_PHASE = "Phase 6"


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


@router.get("/interactions")
async def list_interactions() -> list[dict]:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, _PHASE)


@router.get("/interactions/{interaction_id}")
async def get_interaction(interaction_id: str) -> dict:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, _PHASE)


@router.get("/live")
async def live_events() -> None:
    """Server-sent events fed by audit events as they are written."""
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, _PHASE)


@router.get("/handoffs")
async def handoffs() -> list[dict]:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, _PHASE)


@router.get("/analytics/{panel}")
async def analytics(panel: str) -> dict:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, _PHASE)
