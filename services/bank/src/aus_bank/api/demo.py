"""Demo controls: phone binding, simulated SMS inbox, fault injection, demo reset."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from aus_bank import demo_reset, faults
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


@router.get("/faults")
async def get_fault() -> dict:
    plan = faults.current_fault()
    active = plan.mode is not faults.FaultMode.NONE and plan.remaining > 0
    return {"fault": {"mode": plan.mode.value, "tool": plan.tool and plan.tool.value,
                      "remaining": plan.remaining, "delay_seconds": plan.delay_seconds}
            if active else None}  # fmt: skip


@router.get("/customers")
async def demo_customers(db: DbDep) -> list[dict]:
    """The demo customers a phone can be linked to (synthetic; they hold every product)."""
    async with db.acquire() as conn:
        rows = await conn.fetch(
            "SELECT cif_id, first_name, preferred_language FROM bank.customers"
            " WHERE cif_id = ANY($1) ORDER BY cif_id",
            list(demo_reset.DEMO_CIFS),
        )
    return [dict(r) for r in rows]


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


@router.get("/bindings")
async def list_bindings(db: DbDep) -> list[dict]:
    """Live bindings, phone masked to its last 4 digits."""
    async with db.acquire() as conn:
        rows = await conn.fetch(
            "SELECT phone_last4, cif_id, expires_at FROM control.demo_bindings"
            " WHERE expires_at > now() ORDER BY created_at DESC"
        )
    return [{"phone": f"XXXXXX{r['phone_last4']}", "cif_id": r["cif_id"],
             "expires_at": r["expires_at"].isoformat()} for r in rows]  # fmt: skip


class UnbindRequest(BaseModel):
    phone: str


@router.post("/bindings/remove")
async def unbind_phone(body: UnbindRequest, db: DbDep, keys: KeysDep) -> dict:
    try:
        mobile = normalise_mobile(body.phone)
    except InvalidMobile:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "not an Indian mobile") from None
    async with db.acquire() as conn:
        done = await conn.execute(
            "DELETE FROM control.demo_bindings WHERE phone_hash = $1", keys.mobile_hash(mobile)
        )
    return {"removed": done.endswith(" 1"), "phone": f"XXXXXX{mobile[-4:]}"}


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


@router.get("/reset")
async def reset_preview(db: DbDep) -> dict:
    """How the demo customers differ from the loaded data. Changes nothing."""
    return await demo_reset.demo_state(db)


class ResetRequest(BaseModel):
    unlink_phones: bool = False
    force: bool = False  # reset even while a call on a demo customer is in progress


@router.post("/reset")
async def reset(body: ResetRequest, db: DbDep) -> dict:
    """Put the demo customers back as loaded: cards, locks, read-backs, codes, SMS, fault.
    A full reload of all bank data still needs the admin role: `uv run poe data-load`."""
    try:
        return await demo_reset.reset_demo_customers(
            db, unlink_phones=body.unlink_phones, force=body.force
        )
    except demo_reset.NoBaseline:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "no card baseline yet: run uv run poe data-baseline"
        ) from None
    except demo_reset.CallInProgress as e:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"a call is in progress on a demo customer ({e.args[0]})"
        ) from None
