"""Console API over a real call record in Supabase: list, detail, desk, live feed, analytics.

Run with: uv run poe test-db
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from aus_bank.config import get_settings
from aus_bank.live import LiveBus
from aus_bank.main import create_app
from aus_mockdata.bank import generate

pytestmark = pytest.mark.db

settings = get_settings()
TOKEN = settings.agent_service_token.get_secret_value()
needs_db = pytest.mark.skipif(
    not (settings.database_admin_url.get_secret_value() and TOKEN),
    reason="Supabase and service token not set",
)
C1 = next(c for c in generate().customers if c.cif_id == "CIF0000001")


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app()) as c:
        c.headers["Authorization"] = f"Bearer {TOKEN}"
        if pw := settings.console_password.get_secret_value():
            c.headers["x-console-password"] = pw
        yield c


def test_live_bus_drops_old_events_for_a_slow_listener():
    import asyncio

    async def run():
        bus = LiveBus()
        async with bus.subscribe() as q:
            for i in range(600):
                bus.publish({"n": i})
            assert q.qsize() == 500 and q.get_nowait() == {"n": 100}
        assert bus.listeners == 0

    asyncio.run(run())


@needs_db
def test_a_call_appears_on_every_console_page(client):
    published: list[dict] = []
    bus = client.app.state.live
    original = bus.publish
    bus.publish = lambda e: (published.append(e), original(e))

    call_id = f"test-console-{uuid.uuid4().hex[:10]}"
    start = client.post(
        "/session/start",
        json={"call_id": call_id, "caller_number": C1.mobile, "channel": "eval_text"},
    ).json()
    iid = start["interaction_id"]

    # A caller line with a long number is masked again by the bank.
    r = client.post("/session/turn", json={"call_id": call_id, "speaker": "caller",
                                           "text": "mera number 9876543210 hai",
                                           "language": "hinglish"})  # fmt: skip
    assert r.status_code == 204
    agent_line = {"call_id": call_id, "speaker": "agent", "text": "जी, बताइए।",
                  "stage_ms": {"user_to_bot": 1450}}  # fmt: skip
    client.post("/session/turn", json=agent_line)
    handoff = client.post(
        "/tools/transfer_to_human",
        json={"call_id": call_id, "evidence": {}, "args": {
            "department": "cards_and_fraud", "reason_code": "explicit_request",
            "summary": "Caller asked for a person."}},
    ).json()["data"]["handoff_id"]  # fmt: skip
    r = client.post("/session/end", json={"call_id": call_id, "disposition": "transferred",
                                          "first_response_ms": 1450, "languages": ["hinglish"],
                                          "latency": {"p50_ms": 1450, "turns": 1}})  # fmt: skip
    assert r.status_code == 204
    bus.publish = original

    kinds = [e["kind"] for e in published if e.get("interaction_id") == iid]
    assert kinds.count("turn") == 2 and "event" in kinds

    listed = client.get("/console/interactions", params={"traffic": "eval"}).json()
    row = next(i for i in listed if i["interaction_id"] == iid)
    assert row["turns"] == 2 and row["disposition"] == "transferred" and not row["live"]
    assert row["first_response_ms"] == 1450 and row["latency"]["p50_ms"] == 1450
    assert "hinglish" in row["languages"]
    assert row["caller_masked"].startswith("X") and C1.mobile not in str(row)

    detail = client.get(f"/console/interactions/{iid}").json()
    assert [t["speaker"] for t in detail["turns"]] == ["caller", "agent"]
    assert "9876543210" not in detail["turns"][0]["text"]
    assert any(e["type"] == "escalation.triggered" for e in detail["events"])
    assert all("hash" not in e for e in detail["events"])
    assert detail["handoffs"][0]["handoff_id"] == handoff

    assert client.post(f"/console/interactions/{iid}/verify").json()["intact"] is True

    desk = client.get("/console/handoffs", params={"traffic": "eval"}).json()
    mine = next(h for h in desk if h["handoff_id"] == handoff)
    assert mine["packet"]["department"] == "cards_and_fraud" and len(mine["last_turns"]) == 2
    r = client.post(f"/console/handoffs/{handoff}", json={"status": "accepted"})
    assert r.json()["status"] == "accepted"
    again = client.get(f"/console/interactions/{iid}").json()
    assert again["interaction"]["escalation"]["handoff_status"] == "accepted"
    assert again["handoffs"][0]["accepted_at"]


@needs_db
def test_every_analytics_panel_answers(client):
    panels = client.get("/console/analytics").json()["panels"]
    assert {"outcomes", "latency", "controls"} <= set(panels)
    for panel in panels:
        r = client.get(f"/console/analytics/{panel}", params={"days": 7})
        assert r.status_code == 200, (panel, r.text)
    assert client.get("/console/analytics/nope").status_code == 404


@needs_db
def test_console_needs_the_password_when_one_is_set(client, monkeypatch):
    from pydantic import SecretStr

    monkeypatch.setattr(settings, "console_password", SecretStr("demo-pass"))
    saved = client.headers.pop("x-console-password", None)
    try:
        assert client.get("/console/interactions").status_code == 401
        assert client.post("/console/login", json={"password": "wrong"}).status_code == 401
        assert client.post("/console/login", json={"password": "demo-pass"}).status_code == 204
        assert client.get("/console/interactions", params={"limit": 1}).status_code == 200
    finally:
        client.cookies.clear()
        if saved:
            client.headers["x-console-password"] = saved


C3 = next(c for c in generate().customers if c.cif_id == "CIF0000003")


def _admin(sql: str, *args) -> list[tuple]:
    import psycopg

    dsn = settings.database_admin_url.get_secret_value()
    with psycopg.connect(dsn, sslmode="require", autocommit=True) as conn:
        cur = conn.execute(sql, args)
        return cur.fetchall() if cur.description else []


@needs_db
def test_demo_reset_puts_the_demo_customers_back(client):
    from aus_bank import faults
    from aus_bank.sms_inbox import inbox

    d = C3.debit_card
    _admin("UPDATE bank.debit_cards SET status = 'temp_blocked', ecom_on = %s WHERE cif_id = %s",
           not d.ecom_on, C3.cif_id)  # fmt: skip
    _admin("UPDATE bank.credit_cards SET status = 'perm_blocked' WHERE cif_id = %s", C3.cif_id)
    _admin("UPDATE bank.customers SET preferred_language = 'hinglish' WHERE cif_id = %s",
           C3.cif_id)  # fmt: skip
    _admin("INSERT INTO control.verification_locks VALUES (%s, now() + interval '30 minutes')"
           " ON CONFLICT (cif_id) DO UPDATE SET locked_until = excluded.locked_until",
           C3.cif_id)  # fmt: skip
    inbox.send(C3.cif_id, "test code message", ttl_seconds=300)
    client.post("/demo/faults", json={"mode": "error", "count": 2})

    seen = client.get("/demo/reset").json()
    assert not seen["clean"] and seen["baseline_cards"] > 0
    mine = {c["kind"]: c for c in seen["cards"] if c["cif_id"] == C3.cif_id}
    assert {ch["field"] for ch in mine["debit"]["changes"]} == {"status", "ecom_on"}
    assert mine["debit"]["changes"][0] == {"field": "status", "now": "temp_blocked",
                                           "was": "active"}  # fmt: skip
    blocked = {"field": "status", "now": "perm_blocked", "was": "active"}
    assert mine["credit"]["changes"] == [blocked]
    assert seen["locks"] >= 1 and seen["languages"] >= 1 and seen["codes"] >= 1 and seen["fault"]

    r = client.post("/demo/reset", json={"force": True})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["state"]["clean"], body["state"]
    assert body["phones_unlinked"] is False
    debit = _admin("SELECT status, ecom_on, pos_on, atm_on FROM bank.debit_cards"
                   " WHERE cif_id = %s", C3.cif_id)  # fmt: skip
    assert debit == [("active", d.ecom_on, d.pos_on, d.atm_on)]
    assert _admin("SELECT status FROM bank.credit_cards WHERE cif_id = %s", C3.cif_id) == [
        ("active",)
    ]
    assert not _admin("SELECT 1 FROM control.verification_locks WHERE cif_id = %s", C3.cif_id)
    assert not any(m.cif_id == C3.cif_id for m in inbox.for_customer())
    assert faults.current_fault().mode is faults.FaultMode.NONE


@needs_db
def test_demo_reset_waits_for_a_live_call_unless_forced(client):
    call_id = f"test-reset-{uuid.uuid4().hex[:10]}"
    start = {"call_id": call_id, "caller_number": C3.mobile, "channel": "eval_text"}
    r = client.post("/session/start", json=start)
    assert r.status_code == 200, r.text
    try:
        r = client.post("/demo/reset", json={})
        assert r.status_code == 409 and "in progress" in r.json()["detail"]
        assert client.get("/demo/reset").json()["live_calls"] >= 1
    finally:
        client.post("/session/end", json={"call_id": call_id, "disposition": "abandoned"})
