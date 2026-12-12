"""Demo controls: phone binding, simulated SMS inbox, fault injection."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from aus_bank import faults
from aus_bank.api.deps import DbDep, KeysDep, PolicyDep, require_console_access
from aus_bank.security.pii import InvalidMobile, normalise_mobile
from aus_bank.sms_inbox import inbox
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


class BindingRequest(BaseModel):
    phone: str
    cif_id: str = Field(pattern=r"^CIF\d{7}$")
    minutes: int | None = Field(default=None, ge=1, le=240)


@router.post("/bindings")
async def bind_phone(body: BindingRequest, db: DbDep, keys: KeysDep, policy: PolicyDep) -> dict:
    """Map a judge's phone to a synthetic customer for a limited time (a simulated
    registration). Their next call from that phone is recognised as that customer."""
    try:
        mobile = normalise_mobile(body.phone)
    except InvalidMobile:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "not an Indian mobile") from None
    minutes = body.minutes or policy.limits.demo_binding_minutes
    async with db.acquire() as conn:
        exists = await conn.fetchval("SELECT 1 FROM bank.customers WHERE cif_id = $1", body.cif_id)
        if not exists:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "no such customer")
        await conn.execute(
            "INSERT INTO control.demo_bindings (phone_hash, phone_last4, cif_id, expires_at)"
            " VALUES ($1, $2, $3, now() + make_interval(mins => $4))"
            " ON CONFLICT (phone_hash) DO UPDATE SET cif_id = excluded.cif_id,"
            " expires_at = excluded.expires_at, created_at = now()",
            keys.mobile_hash(mobile), mobile[-4:], body.cif_id, minutes,
        )  # fmt: skip
    return {"bound": f"XXXXXX{mobile[-4:]}", "cif_id": body.cif_id, "minutes": minutes}


@router.get("/sms")
async def sms_inbox(db: DbDep, cif_id: str | None = None) -> list[dict]:
    """Simulated SMS: one-time codes (in memory, until they expire) and card confirmations."""
    otps = [{"cif_id": m.cif_id, "body": m.body, "kind": "otp", "sent_at": m.created}
            for m in inbox.for_customer(cif_id)]  # fmt: skip
    async with db.acquire() as conn:
        rows = await conn.fetch(
            "SELECT cif_id, body, kind, extract(epoch FROM created_at) AS sent_at"
            " FROM control.notifications WHERE ($1::text IS NULL OR cif_id = $1)"
            " ORDER BY created_at DESC LIMIT 50",
            cif_id,
        )
    return sorted(otps + [dict(r) for r in rows], key=lambda m: -float(m["sent_at"]))


@router.post("/reset")
async def reset() -> dict:
    """Reloading data needs the admin role; run `uv run poe data-load` instead."""
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "run: uv run poe data-load")
