"""The public demo page: call the agent from a browser as a demo customer.

Open without the console password, so everything here is limited to what one caller may see
about their own call (aus_bank.web_calls has the limits):

- GET  /try/customers           the demo customers and how to verify as them (synthetic)
- POST /try/call                a ticket for one call: call ID and secret
- GET  /try/call/{call_id}      that call's record, in the console's masked form
- POST /try/call/{call_id}/cancel   the page gave up before the call connected
- GET  /try/live/{call_id}      that call's live feed (server-sent events)
- GET  /try/sms/{call_id}       the simulated SMS for that call's customer

The secret travels in the `t` query parameter: the browser's EventSource cannot send headers.
"""

import logging
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from aus_bank import demo_reset
from aus_bank.api.console import load_interaction, sse
from aus_bank.api.deps import DbDep, KeysDep, LiveDep
from aus_bank.sms_inbox import inbox
from aus_bank.web_calls import MAX_SECONDS, Busy, Ticket
from aus_bank.web_calls import desk as web_calls

log = logging.getLogger(__name__)
router = APIRouter(prefix="/try", tags=["demo page"])

Secret = Annotated[str, Query(alias="t", min_length=8, max_length=64)]


@router.get("/customers")
async def customers(db: DbDep, keys: KeysDep) -> list[dict]:
    """Synthetic customers only. The page shows what a caller needs to verify as them."""
    async with db.acquire() as conn:
        rows = await conn.fetch(
            "SELECT c.cif_id, c.full_name, c.first_name, c.dob_enc, c.mobile_last4,"
            " (SELECT last4 FROM bank.debit_cards d WHERE d.cif_id = c.cif_id LIMIT 1) AS debit,"
            " (SELECT last4 FROM bank.credit_cards k WHERE k.cif_id = c.cif_id LIMIT 1) AS credit"
            " FROM bank.customers c WHERE c.cif_id = ANY($1) ORDER BY c.cif_id",
            list(demo_reset.DEMO_CIFS),
        )
    out = []
    for r in rows:
        dob = date.fromisoformat(keys.decrypt(bytes(r["dob_enc"])))
        out.append({
            "id": r["cif_id"], "name": r["full_name"], "first_name": r["first_name"],
            "phone": f"XXXXXX{r['mobile_last4']}", "dob": dob.isoformat(),
            "dob_keypad": dob.strftime("%d%m%Y"), "debit_last4": r["debit"],
            "credit_last4": r["credit"],
        })  # fmt: skip
    return out


class CallRequest(BaseModel):
    customer: str | None = Field(default=None, pattern=r"^CIF\d{7}$")  # None: not a customer
    fresh: bool = True  # put the customer's cards and locks back as loaded first


@router.post("/call")
async def new_call(body: CallRequest, request: Request, db: DbDep) -> dict:
    if body.customer and body.customer not in demo_reset.DEMO_CIFS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not a demo customer")
    client = request.client.host if request.client else "unknown"
    try:
        ticket = web_calls.issue(body.customer, client)
    except Busy as exc:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(exc)) from None
    fresh = False
    if body.customer and body.fresh and not await _on_a_call(db, body.customer):
        await demo_reset.restore_customer(db, body.customer)
        fresh = True
    log.info("demo page call issued (%s, %s)", body.customer or "not a customer",
             "fresh data" if fresh else "data as it is")  # fmt: skip
    return {"call_id": ticket.call_id, "token": ticket.token, "max_seconds": MAX_SECONDS,
            "fresh": fresh}  # fmt: skip


async def _on_a_call(db, cif_id: str) -> bool:
    """A phone call in progress as this customer (the desk only knows the page's calls)."""
    async with db.acquire() as conn:
        return bool(await conn.fetchval(
            "SELECT count(*) FROM control.sessions WHERE cif_id = $1 AND ended_at IS NULL"
            f" AND started_at > now() - interval '{demo_reset.LIVE_MINUTES} minutes'",
            cif_id,
        ))  # fmt: skip


def _ticket(call_id: str, token: str) -> Ticket:
    ticket = web_calls.get(call_id, token)
    if ticket is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such call")
    return ticket


@router.get("/call/{call_id}")
async def call_record(call_id: str, t: Secret, db: DbDep) -> dict:
    ticket = _ticket(call_id, t)
    record = None
    if ticket.interaction_id:
        async with db.acquire() as conn:
            record = await load_interaction(conn, ticket.interaction_id)
    return {"interaction_id": ticket.interaction_id, "ended": ticket.ended is not None,
            "record": record}  # fmt: skip


@router.post("/call/{call_id}/cancel", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_call(call_id: str, t: Secret) -> None:
    """Frees the customer and the place at once when the call never reached the agent.
    Does nothing to a call the agent has claimed."""
    _ticket(call_id, t)
    web_calls.cancel(call_id, t)


@router.get("/live/{call_id}")
async def call_feed(call_id: str, t: Secret, request: Request, live: LiveDep):
    ticket = _ticket(call_id, t)
    # interaction_id is set when the session starts, which may be after the page subscribes.
    return sse(request, live, lambda item: bool(ticket.interaction_id)
               and item.get("interaction_id") == ticket.interaction_id)  # fmt: skip


@router.get("/sms/{call_id}")
async def call_sms(call_id: str, t: Secret, db: DbDep) -> list[dict]:
    """The customer's simulated SMS during this call: one-time codes and card confirmations."""
    ticket = _ticket(call_id, t)
    if ticket.cif_id is None:
        return []
    otps = [{"body": m.body, "kind": "otp", "sent_at": m.created}
            for m in inbox.for_customer(ticket.cif_id)]  # fmt: skip
    async with db.acquire() as conn:
        rows = await conn.fetch(
            "SELECT body, kind, extract(epoch FROM created_at) AS sent_at"
            " FROM control.notifications WHERE cif_id = $1"
            " AND created_at > now() - interval '15 minutes' ORDER BY created_at DESC LIMIT 20",
            ticket.cif_id,
        )
    return sorted(otps + [dict(r) for r in rows], key=lambda m: -float(m["sent_at"]))
