import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from aus_agent.call_registry import registry
from aus_agent.plivo_xml import answer_xml, stream_url_for, transfer_xml
from aus_agent.server import app


def test_answer_xml_is_bidirectional_mulaw_8k_and_hangs_up_after():
    root = ET.fromstring(answer_xml("wss://bot.example.com/plivo/ws"))
    stream = root.find("Stream")
    assert stream is not None
    assert stream.get("bidirectional") == "true"
    assert stream.get("keepCallAlive") == "true"
    assert stream.get("contentType") == "audio/x-mulaw;rate=8000"
    assert stream.text == "wss://bot.example.com/plivo/ws"
    assert root[-1].tag == "Hangup"  # no silent wait once the agent ends the call


def test_transfer_xml_escapes_and_dials():
    root = ET.fromstring(
        transfer_xml(
            "+919800000000", "+918000000000", "Connecting you & your details", "https://x/a"
        )
    )
    assert root.find("Dial/Number").text == "+919800000000"
    assert "&" in root.find("Speak").text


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
