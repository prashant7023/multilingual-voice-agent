"""Demo controls: phone binding, simulated SMS inbox, fault injection, reset."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from aus_bank import faults
from aus_bank.api.deps import require_console_access
from aus_shared.tools import ToolName

router = APIRouter(prefix="/demo", tags=["demo"], dependencies=[Depends(require_console_access)])


class FaultRequest(BaseModel):
    mode: faults.FaultMode
    tool: ToolName | None = None
    count: int = 1
    delay_seconds: float = 1.0


@router.post("/faults")
async def set_fault(body: FaultRequest) -> dict:
    faults.set_fault(
        faults.FaultPlan(
            mode=body.mode, tool=body.tool, remaining=body.count, delay_seconds=body.delay_seconds
        )
    )
    return {"fault": body.model_dump()}


@router.delete("/faults")
async def clear_fault() -> dict:
    faults.clear_fault()
    return {"fault": None}


@router.post("/bindings")
async def bind_phone() -> dict:
    """Map a judge's phone to a synthetic customer for 30 minutes. Phase 3."""
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Phase 3")


@router.get("/sms")
async def sms_inbox() -> list[dict]:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Phase 3")


@router.post("/reset")
async def reset() -> dict:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Phase 3")
