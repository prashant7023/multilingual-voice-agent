"""Read-only console API: live call stream, interactions, chain verification, analytics. Phase 6."""

from fastapi import APIRouter, Depends, HTTPException, status

from aus_bank.api.deps import require_console_access

router = APIRouter(
    prefix="/console", tags=["console"], dependencies=[Depends(require_console_access)]
)

_PHASE = "Phase 6"


@router.get("/interactions")
async def list_interactions() -> list[dict]:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, _PHASE)


@router.get("/interactions/{interaction_id}")
async def get_interaction(interaction_id: str) -> dict:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, _PHASE)


@router.post("/interactions/{interaction_id}/verify")
async def verify_chain(interaction_id: str) -> dict:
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
