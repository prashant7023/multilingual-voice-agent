"""End-to-end journeys over HTTP against Supabase, as the agent service will make them.

Run with: uv run poe test-db   (needs .env and `uv run poe data` done once)
Card states and locks for the demo customers are restored before and after.
"""

import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from aus_bank.config import get_settings
from aus_bank.main import create_app
from aus_bank.sms_inbox import inbox
from aus_mockdata.bank import generate

pytestmark = pytest.mark.db

settings = get_settings()
ADMIN = settings.database_admin_url.get_secret_value()
TOKEN = settings.agent_service_token.get_secret_value()
needs_db = pytest.mark.skipif(not (ADMIN and TOKEN), reason="Supabase and service token not set")

DATA = {c.cif_id: c for c in generate().customers}
C1, C2, C3 = DATA["CIF0000001"], DATA["CIF0000002"], DATA["CIF0000003"]


def _restore() -> None:
    with psycopg.connect(ADMIN, sslmode="require", autocommit=True) as conn:
        for c in (C1, C2, C3):
            d = c.debit_card
            conn.execute(
                "UPDATE bank.debit_cards SET status = 'active', ecom_on = %s, pos_on = %s,"
                " atm_on = %s WHERE cif_id = %s",
                (d.ecom_on, d.pos_on, d.atm_on, c.cif_id),
            )
            conn.execute(
                "UPDATE bank.credit_cards SET status = 'active' WHERE cif_id = %s", (c.cif_id,)
            )
            conn.execute("DELETE FROM control.verification_locks WHERE cif_id = %s", (c.cif_id,))


def _card(cif: str) -> dict:
    with psycopg.connect(ADMIN, sslmode="require") as conn:
        row = conn.execute(
            "SELECT status, ecom_on FROM bank.debit_cards WHERE cif_id = %s", (cif,)
        ).fetchone()
    return {"status": row[0], "ecom_on": row[1]}


@pytest.fixture(scope="module")
def client():
    _restore()
    with TestClient(create_app()) as c:
        c.headers["Authorization"] = f"Bearer {TOKEN}"
        yield c
    _restore()


class Call:
    """One phone call, driven the way the agent service drives it."""

    def __init__(self, client: TestClient, number: str | None, channel: str = "eval_text"):
        self.c = client
        self.id = f"test-{uuid.uuid4().hex[:12]}"
        r = client.post(
            "/session/start", json={"call_id": self.id, "caller_number": number, "channel": channel}
        )
        assert r.status_code == 200, r.text
        self.start = r.json()

    def tool(self, name: str, evidence: dict | None = None, **args) -> dict:
        r = self.c.post(
            f"/tools/{name}", json={"call_id": self.id, "args": args, "evidence": evidence or {}}
        )
        assert r.status_code == 200, r.text
        return r.json()

    def keypad(self, digits: str) -> dict:
        r = self.c.post("/session/keypad", json={"call_id": self.id, "digits": digits})
        assert r.status_code == 200, r.text
        return r.json()

    def end(self, disposition: str = "completed") -> None:
        r = self.c.post("/session/end", json={"call_id": self.id, "disposition": disposition})
        assert r.status_code == 204


def ddmmyyyy(d) -> str:
    return d.strftime("%d%m%Y")


def spoken(mobile: str) -> str:
    return f"+91 {mobile[:5]} {mobile[5:]}"


@needs_db
def test_personal_information_journey(client):
    call = Call(client, spoken(C1.mobile))
    assert call.start["recognised"] is True

    # No data before verification.
    assert call.tool("get_account_balance")["status"] == "needs_verification"

    r = call.tool("start_verification")
    assert r["status"] == "ok" and r["say"]
    bad = call.keypad("01011900#")
    assert bad["accepted"] is False and bad["status"] == "VERIFICATION_FAILED"
    good = call.keypad(ddmmyyyy(C1.dob) + "#")
    assert good["accepted"] is True and good["auth_level"] == 2

    # Two accounts and no hint: the server makes the agent ask.
    r = call.tool("get_account_balance")
    assert r["status"] == "needs_clarification" and len(r["options"]) == 2

    second = C1.accounts[1]
    r = call.tool("get_account_balance", account_hint=f"ending {second.number[-4:]}")
    assert r["status"] == "ok"
    assert r["data"]["balance"]["value"] == f"{second.balance:.2f}".rstrip("0").rstrip(".")
    assert second.number not in str(r)  # never the full account number

    r = call.tool("get_fixed_deposit")
    fd = r["data"]["fixed_deposits"][0]
    assert fd["rate_pct"] == str(C1.fixed_deposit.rate_pct)
    assert float(fd["maturity_amount_estimate"]["value"]) > float(C1.fixed_deposit.principal)

    r = call.tool("get_loan_details")
    assert r["data"]["loans"][0]["emis_left"] == C1.loan.emis_left

    r = call.tool("get_recent_transactions", account_hint="loan")
    assert r["status"] == "ok" and 1 <= len(r["data"]["transactions"]) <= 5

    # Another customer's account cannot be reached: nothing takes a customer ID.
    r = call.tool("get_account_balance", account_hint=f"ending {C2.accounts[0].number[-4:]}")
    assert r["status"] == "not_found"
    call.end("answered")


@needs_db
def test_card_block_needs_a_completed_readback_and_a_clear_yes(client):
    call = Call(client, C1.mobile)
    call.tool("start_verification")
    assert call.keypad(ddmmyyyy(C1.dob))["auth_level"] == 2

    prep = call.tool("prepare_card_action", card_hint="debit card", action="block_temporary")
    assert prep["status"] == "ok" and "Shall I go ahead" in prep["say"]
    pid = prep["data"]["pending_id"]

    r = call.tool(
        "confirm_card_action",
        {"last_user_transcript": "haan", "readback_completed": False},
        pending_id=pid,
    )
    assert r["status"] == "not_confirmed" and r["reason"] == "READBACK_INCOMPLETE"
    assert _card(C1.cif_id)["status"] == "active"

    r = call.tool(
        "confirm_card_action",
        {"last_user_transcript": "haan lekin pehle batao", "readback_completed": True},
        pending_id=pid,
    )
    assert r["reason"] == "UNCLEAR_REPLY"

    r = call.tool(
        "confirm_card_action",
        {"last_user_transcript": "nahi, rehne do", "readback_completed": True},
        pending_id=pid,
    )
    assert r["reason"] == "CALLER_DECLINED"
    assert _card(C1.cif_id)["status"] == "active"

    prep = call.tool("prepare_card_action", card_hint="debit", action="block_temporary")
    pid = prep["data"]["pending_id"]
    yes = {"last_user_transcript": "haan kar do", "readback_completed": True}
    done = call.tool("confirm_card_action", yes, pending_id=pid)
    assert done["status"] == "ok" and done["reference"].startswith("AUC")
    assert _card(C1.cif_id)["status"] == "temp_blocked"
    again = call.tool("confirm_card_action", yes, pending_id=pid)
    assert again["reference"] == done["reference"]  # idempotent

    # Re-enabling increases risk: it needs the one-time code (L3).
    r = call.tool("prepare_card_action", card_hint="debit", action="unblock")
    assert r["status"] == "needs_step_up"
    assert call.tool("request_step_up")["status"] == "ok"
    sms = [m for m in inbox.for_customer(C1.cif_id) if "one-time code" in m.body][-1]
    code = sms.body.split(":")[1].strip().split()[0]
    assert call.keypad("000000" if code != "000000" else "111111")["accepted"] is False
    assert call.keypad(code)["auth_level"] == 3

    prep = call.tool("prepare_card_action", card_hint="debit", action="unblock")
    done = call.tool(
        "confirm_card_action",
        {"keypad_digit": "1", "readback_completed": True},
        pending_id=prep["data"]["pending_id"],
    )
    assert done["status"] == "ok"
    assert _card(C1.cif_id)["status"] == "active"

    # The pending action belongs to this call only.
    other = Call(client, C1.mobile)
    other.tool("start_verification")
    other.keypad(ddmmyyyy(C1.dob))
    r = other.tool("confirm_card_action", yes, pending_id=pid)
    assert r["reason"] == "PENDING_UNKNOWN"
    other.end("abandoned")

    r = call.tool(
        "transfer_to_human",
        department="cards_and_fraud",
        reason_code="fraud_reported",
        summary="Unknown card transaction reported; card blocked, then unblocked.",
    )
    assert r["status"] == "ok" and r["data"]["transfer_pending"] is True
    call.end("transferred")

    verify = client.post(f"/console/interactions/{call.start['interaction_id']}/verify").json()
    assert verify["intact"] is True and verify["events"] > 20


@needs_db
def test_three_wrong_answers_lock_verification(client):
    call = Call(client, C2.mobile)
    call.tool("start_verification")
    for _ in range(2):
        assert call.keypad("0000")["status"] == "VERIFICATION_FAILED"
    third = call.keypad("0000")
    assert third["status"] == "VERIFICATION_LOCKED"
    # The lock follows the customer into a new call, and says nothing about which field failed.
    retry = Call(client, C2.mobile)
    r = retry.tool("start_verification")
    assert r["reason"] == "VERIFICATION_LOCKED"
    assert "date of birth" not in (r.get("say") or "").lower()
    call.end("abandoned")
    retry.end("transferred")


@needs_db
def test_unregistered_caller_gets_products_but_not_verification(client):
    call = Call(client, "9000000001")
    assert call.start["recognised"] is False
    r = call.tool("start_verification")
    assert r["reason"] == "NOT_REGISTERED"
    r = call.tool("get_rate", product="FD", tenure="1 year")
    assert r["status"] == "ok"
    call.end("answered")


@needs_db
def test_demo_binding_recognises_a_judges_phone(client):
    judge = "9" + uuid.uuid4().int.__str__()[:9]
    r = client.post("/demo/bindings", json={"phone": judge, "cif_id": C3.cif_id, "minutes": 5})
    assert r.status_code == 200, r.text
    call = Call(client, judge)
    assert call.start["recognised"] is True
    call.end("answered")


@needs_db
def test_transfer_moves_the_line_to_the_desk_for_this_call_only(client, monkeypatch):
    from aus_bank.telephony import plivo

    moved: list[tuple[str, str]] = []

    async def fake_transfer(auth_id, auth_token, call_uuid, aleg_url):
        moved.append((call_uuid, aleg_url))

    monkeypatch.setattr(plivo, "transfer_call", fake_transfer)
    monkeypatch.setattr(settings, "desk_general_number", "919800000000")
    monkeypatch.setattr(settings, "desk_cards_number", "")
    monkeypatch.setattr(settings, "plivo_auth_id", "test-id")
    monkeypatch.setattr(settings, "plivo_auth_token", SecretStr("test-token"))
    monkeypatch.setattr(settings, "public_base_url", "https://bot.example.com")

    call = Call(client, C1.mobile)
    # No handoff yet: nothing to move.
    r = client.post("/session/transfer", json={"call_id": call.id})
    assert r.status_code == 409
    handoff = call.tool(
        "transfer_to_human",
        department="cards_and_fraud",
        reason_code="explicit_request",
        summary="Caller asked for a person about a card.",
    )["data"]["handoff_id"]

    r = client.post("/session/transfer", json={"call_id": call.id})
    assert r.json() == {"moved": True}
    assert moved == [(call.id, f"https://bot.example.com/plivo/transfer?handoff={handoff}")]

    # The webhook gets the desk (cards falls back to general) only for the matching call.
    params = {"handoff_id": handoff, "call_id": call.id}
    target = client.get("/session/transfer-target", params=params).json()
    assert target["desk_number"] == "919800000000" and target["caller_id"]
    other = {"handoff_id": handoff, "call_id": "someone-else"}
    assert client.get("/session/transfer-target", params=other).status_code == 404

    r = client.post(
        "/session/transfer-result",
        json={"call_id": call.id, "handoff_id": handoff, "dial_status": "completed"},
    )
    assert r.status_code == 204
    with psycopg.connect(ADMIN, sslmode="require") as conn:
        status = conn.execute(
            "SELECT status FROM control.handoffs WHERE handoff_id = %s", (handoff,)
        ).fetchone()[0]
    assert status == "accepted"
    call.end("transferred")


@needs_db
def test_transfer_without_a_desk_becomes_a_callback_with_a_server_sentence(client, monkeypatch):
    monkeypatch.setattr(settings, "desk_general_number", "")
    monkeypatch.setattr(settings, "desk_cards_number", "")
    call = Call(client, C2.mobile)
    call.tool(
        "transfer_to_human",
        department="general",
        reason_code="explicit_request",
        summary="Caller asked for a person.",
    )
    r = client.post("/session/transfer", json={"call_id": call.id, "language": "en"}).json()
    assert r["moved"] is False and "couldn't connect you" in r["say"]
    call.end("answered")
