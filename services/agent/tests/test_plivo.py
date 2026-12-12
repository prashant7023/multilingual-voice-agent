import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from aus_agent.call_registry import registry
from aus_agent.plivo_xml import after_dial_xml, answer_xml, stream_url_for, transfer_xml
from aus_agent.server import app
from aus_shared.api import TransferTarget


def test_answer_xml_is_bidirectional_mulaw_8k_and_hangs_up_after():
    root = ET.fromstring(answer_xml("wss://bot.example.com/plivo/ws"))
    stream = root.find("Stream")
    assert stream is not None
    assert stream.get("bidirectional") == "true"
    assert stream.get("keepCallAlive") == "true"
    assert stream.get("contentType") == "audio/x-mulaw;rate=8000"
    assert stream.text == "wss://bot.example.com/plivo/ws"
    assert root[-1].tag == "Hangup"  # no silent wait once the agent ends the call


def test_transfer_xml_rings_the_desk_and_reports_back():
    root = ET.fromstring(transfer_xml("919800000000", "+918000000000", "https://x/d?h=1&c=2"))
    dial = root.find("Dial")
    assert dial is not None and dial.find("Number").text == "919800000000"
    assert dial.get("callerId") == "+918000000000"
    assert dial.get("action") == "https://x/d?h=1&c=2"
    assert root.find("Speak") is None  # the agent already said 'connecting you'


def test_after_dial_apologises_only_when_nobody_answered():
    answered = ET.fromstring(after_dial_xml(answered=True))
    missed = ET.fromstring(after_dial_xml(answered=False))
    assert answered.find("Speak") is None and answered[-1].tag == "Hangup"
    assert missed.find("Speak") is not None and missed[-1].tag == "Hangup"


class _DeskBank:
    """Stands in for the bank: one known handoff on one known call."""

    def __init__(self) -> None:
        self.results: list[tuple[str, str, str]] = []

    async def transfer_target(self, handoff_id: str, call_id: str) -> TransferTarget | None:
        if (handoff_id, call_id) == ("h-1", "uuid-9"):
            return TransferTarget(desk_number="919800000000", caller_id="918000000000")
        return None

    async def transfer_result(self, call_id: str, handoff_id: str, dial_status: str) -> None:
        self.results.append((call_id, handoff_id, dial_status))

    async def aclose(self) -> None:
        pass


def test_transfer_webhook_dials_only_a_known_handoff():
    bank = _DeskBank()
    app.state.bank = bank
    try:
        with TestClient(app) as client:
            ok = client.post("/plivo/transfer?handoff=h-1", data={"CallUUID": "uuid-9"})
            dial = ET.fromstring(ok.text).find("Dial")
            assert dial is not None and dial.find("Number").text == "919800000000"
            assert "/plivo/dial-status?handoff=h-1" in dial.get("action")

            wrong_call = client.post("/plivo/transfer?handoff=h-1", data={"CallUUID": "other"})
            assert ET.fromstring(wrong_call.text).find("Dial") is None

            done = client.post(
                "/plivo/dial-status?handoff=h-1",
                data={"CallUUID": "uuid-9", "DialStatus": "no-answer"},
            )
            assert ET.fromstring(done.text).find("Speak") is not None
        assert bank.results == [("uuid-9", "h-1", "no-answer")]
    finally:
        app.state.bank = None


@pytest.mark.parametrize(
    ("base", "expected"),
    [
        ("https://abc.ngrok.app", "wss://abc.ngrok.app/plivo/ws"),
        ("http://localhost:8000/", "ws://localhost:8000/plivo/ws"),
    ],
)
def test_stream_url(base, expected):
    assert stream_url_for(base) == expected


def test_answer_endpoint_records_caller_by_call_uuid():
    with TestClient(app) as client:
        r = client.post(
            "/plivo/answer",
            data={"CallUUID": "uuid-1", "From": "919812345678", "To": "918000000000"},
        )
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("application/xml")
    info = registry.pop("uuid-1")
    assert info is not None and info.caller_number == "919812345678"


def test_answer_without_call_uuid_is_rejected():
    with TestClient(app) as client:
        assert client.post("/plivo/answer", data={}).status_code == 400
