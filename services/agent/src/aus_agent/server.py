"""Agent service entry point: `uv run poe agent`.

Phone flow (docs/design/architecture.md, "Call lifecycle"), Plivo-style streaming (Plivo and
Vobiz speak the same protocol):
  1. The provider calls /plivo/answer with CallUUID, From, To -> we record the caller and
     return Stream XML
  2. The provider opens /plivo/ws -> we look up the caller by call ID and run the voice call
  3. The call ends: we close the bank session. For a transfer, the provider's transfer API is
     called first and the stream closed after (auto_hang_up=False).
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import Response
from loguru import logger
from pipecat.frames.frames import EndFrame
from pipecat.runner.utils import parse_telephony_websocket
from pipecat.serializers.plivo import PlivoFrameSerializer
from pipecat.transports.websocket.fastapi import (
    FastAPIWebsocketParams,
    FastAPIWebsocketTransport,
)

from aus_agent.bank_client import BankClient
from aus_agent.bot import run_call
from aus_agent.call_registry import CallInfo, registry
from aus_agent.config import get_settings
from aus_agent.plivo_xml import after_dial_xml, answer_xml, stream_url_for, transfer_xml
from aus_agent.services import PHONE_SAMPLE_RATE
from aus_agent.voice.call import VoiceCall
from aus_shared.events import CallChannel


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    s = get_settings()
    if not getattr(app.state, "bank", None):  # tests and the simulator may inject their own
        app.state.bank = BankClient(s.bank_service_url, s.agent_service_token.get_secret_value())
    yield
    await app.state.bank.aclose()


app = FastAPI(title="AU Saathi agent", version="0.5.0", lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    return {"service": "agent"}


@app.api_route("/plivo/answer", methods=["GET", "POST"])
async def plivo_answer(request: Request) -> Response:
    # Phase 5: validate the provider's request signature before trusting any field.
    params = dict(request.query_params)
    if request.method == "POST":
        params.update({k: str(v) for k, v in (await request.form()).items()})
    call_uuid = params.get("CallUUID", "")
    if not call_uuid:
        return Response("missing CallUUID", status_code=400)
    registry.put(CallInfo(call_uuid, params.get("From"), params.get("To")))
    s = get_settings()
    xml = answer_xml(
        stream_url_for(s.public_base_url),
        status_callback_url=f"{s.public_base_url.rstrip('/')}/plivo/stream-status",
    )
    return Response(xml, media_type="application/xml")


@app.post("/plivo/hangup")
async def plivo_hangup(request: Request) -> dict:
    form = await request.form()
    logger.info(f"Call {form.get('CallUUID')} hung up: {form.get('HangupCause')}")
    return {"ok": True}


@app.post("/plivo/stream-status")
async def plivo_stream_status(request: Request) -> dict:
    form = await request.form()
    logger.info(f"Stream status {form.get('Event')} for call {form.get('CallUUID')}")
    return {"ok": True}


async def _form(request: Request) -> dict[str, str]:
    params = dict(request.query_params)
    if request.method == "POST":
        params.update({k: str(v) for k, v in (await request.form()).items()})
    return params


def _xml(body: str) -> Response:
    return Response(body, media_type="application/xml")


@app.api_route("/plivo/transfer", methods=["GET", "POST"])
async def plivo_transfer(request: Request) -> Response:
    """Plivo fetches this after the bank calls the Transfer API: ring the desk. The desk's
    number comes from the bank for this handoff and call only."""
    params = await _form(request)
    call_uuid, handoff = params.get("CallUUID", ""), params.get("handoff", "")
    target = await request.app.state.bank.transfer_target(handoff, call_uuid)
    if target is None:
        logger.warning(f"Call {call_uuid}: no desk to ring for this handoff")
        return _xml(after_dial_xml(answered=False))
    base = get_settings().public_base_url.rstrip("/")
    logger.info(f"Call {call_uuid}: ringing the desk")
    return _xml(transfer_xml(target.desk_number, target.caller_id,
                             f"{base}/plivo/dial-status?handoff={handoff}"))  # fmt: skip


@app.api_route("/plivo/dial-status", methods=["GET", "POST"])
async def plivo_dial_status(request: Request) -> Response:
    """The desk call ended, or was never answered."""
    params = await _form(request)
    call_uuid, status = params.get("CallUUID", ""), params.get("DialStatus", "")
    logger.info(f"Call {call_uuid}: desk dial {status} ({params.get('DialHangupCause', '')})")
    await request.app.state.bank.transfer_result(call_uuid, params.get("handoff", ""), status)
    return _xml(after_dial_xml(answered=status.lower() == "completed"))


@app.websocket("/web/ws")
async def web_ws(websocket: WebSocket, call: str = "", t: str = "") -> None:
    """A call from the public demo page. The browser speaks the same streaming protocol as
    Plivo (8 kHz mu-law, `media`, `dtmf`, `stop` in; `playAudio`, `clearAudio` out), so the
    call runs through exactly the phone pipeline. The bank issued the ticket (`call`, `t`) and
    recognises the caller from it; we only claim it. The call is cut at WEB_CALL_SECONDS."""
    bank = websocket.app.state.bank
    if not call or not t or not await bank.claim_web_call(call, t):
        await websocket.close(code=1008)  # policy violation: no valid ticket
        return
    await websocket.accept()
    _, call_data = await parse_telephony_websocket(websocket)
    if call_data.get("call_id") != call:
        await websocket.close(code=1008)
        return
    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            serializer=PlivoFrameSerializer(
                stream_id=call_data["stream_id"],
                call_id=call,
                params=PlivoFrameSerializer.InputParams(auto_hang_up=False),
            ),
        ),
    )
    voice = VoiceCall(bank, get_settings(), call, None, CallChannel.BROWSER,
                      sample_rate=PHONE_SAMPLE_RATE)  # fmt: skip
    limit = asyncio.create_task(_time_limit(voice))
    try:
        await run_call(voice, transport)
    finally:
        limit.cancel()


WEB_CALL_SECONDS = 300  # the bank's ticket allows the same (aus_bank.web_calls.MAX_SECONDS)


async def _time_limit(voice: VoiceCall) -> None:
    await asyncio.sleep(WEB_CALL_SECONDS)
    worker = getattr(voice, "worker", None)
    if worker is not None and not worker.has_finished():
        logger.info(f"Call {voice.call_id}: demo page time limit reached; hanging up")
        await worker.queue_frame(EndFrame())


@app.websocket("/plivo/ws")
async def plivo_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    _, call_data = await parse_telephony_websocket(websocket)
    call_id, stream_id = call_data["call_id"], call_data["stream_id"]
    info = registry.pop(call_id)  # the caller's number, captured at the Answer URL
    s = get_settings()
    serializer = PlivoFrameSerializer(
        stream_id=stream_id,
        call_id=call_id,
        auth_id=s.plivo_auth_id or None,
        auth_token=s.plivo_auth_token.get_secret_value() or None,
        params=PlivoFrameSerializer.InputParams(auto_hang_up=False),
    )
    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            serializer=serializer,
        ),
    )
    call = VoiceCall(
        websocket.app.state.bank,
        s,
        call_id,
        info.caller_number if info else None,
        # The Plivo simulator sets this, so its calls are recorded as eval traffic.
        getattr(websocket.app.state, "call_channel", None) or CallChannel.PHONE,
        sample_rate=PHONE_SAMPLE_RATE,
    )
    await run_call(call, transport)
