"""Agent service entry point: `uv run poe agent`.

Plivo flow (docs/design/architecture.md, "Call lifecycle"):
  1. Plivo calls /plivo/answer with CallUUID, From, To -> we record the caller, return Stream XML
  2. Plivo opens /plivo/ws -> we look up the caller by call ID and run the pipeline
  3. On a normal end we hang up explicitly; for a transfer the bank calls Plivo's Transfer API
     first and we close the stream after (auto_hang_up=False)
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import Response
from loguru import logger

from aus_agent.bank_client import BankClient
from aus_agent.call_registry import CallInfo, registry
from aus_agent.config import get_settings
from aus_agent.plivo_xml import answer_xml, stream_url_for


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    s = get_settings()
    app.state.bank = BankClient(s.bank_service_url, s.agent_service_token.get_secret_value())
    yield
    await app.state.bank.aclose()


app = FastAPI(title="AU Saathi agent", version="0.1.0", lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    return {"service": "agent"}


@app.api_route("/plivo/answer", methods=["GET", "POST"])
async def plivo_answer(request: Request) -> Response:
    # Phase 5: validate Plivo's request signature before trusting any field.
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


@app.post("/plivo/stream-status")
async def plivo_stream_status(request: Request) -> dict:
    form = await request.form()
    logger.info(f"Stream status {form.get('Event')} for call {form.get('CallUUID')}")
    return {"ok": True}


@app.websocket("/plivo/ws")
async def plivo_ws(websocket: WebSocket) -> None:
    """Phase 5: parse the Plivo start event, build the transport with PlivoFrameSerializer
    (auto_hang_up=False), start the bank session, run bot.build_worker, end the session."""
    await websocket.accept()
    logger.warning("Phone pipeline not wired yet (Phase 5); closing stream")
    await websocket.close()
