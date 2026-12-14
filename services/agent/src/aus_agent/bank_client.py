"""HTTP client for the bank service. The agent's only route to bank data."""

import contextlib
from typing import Any

import httpx

from aus_shared.api import (
    AgentEventRequest,
    DialResultRequest,
    KeypadRequest,
    KeypadResponse,
    SessionEndRequest,
    SessionStartRequest,
    SessionStartResponse,
    ToolCallRequest,
    TransferLineRequest,
    TransferLineResponse,
    TransferTarget,
    TurnEvidence,
    TurnRequest,
    WebClaimRequest,
)
from aus_shared.envelope import ReasonCode, ResultStatus, ToolResult
from aus_shared.events import CallChannel, Disposition
from aus_shared.tools import ToolName


class BankClient:
    def __init__(
        self,
        base_url: str,
        token: str,
        timeout: float = 3.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        """`transport` lets tests and the text chat run the bank app in-process."""
        self._http = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=timeout,
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def event(self, call_id: str, type: str, summary: dict[str, Any]) -> None:
        """Best effort: a failed audit post must never break the call."""
        body = AgentEventRequest(call_id=call_id, type=type, summary=summary)
        with contextlib.suppress(httpx.HTTPError):
            await self._http.post("/session/event", json=body.model_dump(mode="json"))

    async def claim_web_call(self, call_id: str, token: str) -> bool:
        """A demo page ticket: valid once. False if unknown, used or expired."""
        body = WebClaimRequest(call_id=call_id, token=token)
        try:
            r = await self._http.post("/session/web-claim", json=body.model_dump())
        except httpx.HTTPError:
            return False
        return r.status_code == 204

    async def start_session(
        self, call_id: str, caller_number: str | None, channel: CallChannel
    ) -> SessionStartResponse:
        body = SessionStartRequest(call_id=call_id, caller_number=caller_number, channel=channel)
        r = await self._http.post("/session/start", json=body.model_dump(mode="json"))
        r.raise_for_status()
        return SessionStartResponse.model_validate(r.json())

    async def end_session(
        self,
        call_id: str,
        disposition: Disposition,
        *,
        first_response_ms: int | None = None,
        latency: dict[str, float] | None = None,
        languages: list[str] | None = None,
    ) -> None:
        body = SessionEndRequest(
            call_id=call_id,
            disposition=disposition,
            first_response_ms=first_response_ms,
            latency=latency or {},
            languages=languages or [],
        )
        r = await self._http.post("/session/end", json=body.model_dump(mode="json"))
        r.raise_for_status()

    async def turn(
        self,
        call_id: str,
        speaker: str,
        text: str,
        language: str | None = None,
        stage_ms: dict[str, float] | None = None,
    ) -> None:
        """A transcript line for the console. Best effort: never breaks the call."""
        body = TurnRequest(call_id=call_id, speaker=speaker, text=text[:2000],
                           language=language, stage_ms=stage_ms or {})  # fmt: skip
        with contextlib.suppress(httpx.HTTPError):
            await self._http.post("/session/turn", json=body.model_dump(mode="json"))

    async def keypad(self, call_id: str, digits: str) -> KeypadResponse:
        r = await self._http.post(
            "/session/keypad", json=KeypadRequest(call_id=call_id, digits=digits).model_dump()
        )
        r.raise_for_status()
        return KeypadResponse.model_validate(r.json())

    async def call_tool(
        self, call_id: str, name: ToolName, args: dict[str, Any], evidence: TurnEvidence
    ) -> ToolResult:
        """Any transport failure becomes `unavailable`: the agent must never guess a result."""
        body = ToolCallRequest(call_id=call_id, args=args, evidence=evidence)
        try:
            r = await self._http.post(f"/tools/{name}", json=body.model_dump(mode="json"))
            r.raise_for_status()
            return ToolResult.model_validate(r.json())
        except httpx.TimeoutException:
            return ToolResult.refused(ResultStatus.UNAVAILABLE, ReasonCode.BANK_TIMEOUT)
        except httpx.HTTPError:
            return ToolResult.refused(ResultStatus.UNAVAILABLE, ReasonCode.BANK_ERROR)

    # --- moving the phone line to a person (telephony code only, never the LLM) -----------
    async def transfer_line(self, call_id: str, language: str | None) -> TransferLineResponse:
        """A failure here is a failed transfer: the caller hears the bank's fallback, if any."""
        body = TransferLineRequest(call_id=call_id, language=language)
        try:
            r = await self._http.post("/session/transfer", json=body.model_dump(), timeout=8.0)
            r.raise_for_status()
            return TransferLineResponse.model_validate(r.json())
        except httpx.HTTPError:
            return TransferLineResponse(moved=False)

    async def transfer_target(self, handoff_id: str, call_id: str) -> TransferTarget | None:
        try:
            r = await self._http.get(
                "/session/transfer-target", params={"handoff_id": handoff_id, "call_id": call_id}
            )
            r.raise_for_status()
            return TransferTarget.model_validate(r.json())
        except httpx.HTTPError:
            return None

    async def transfer_result(self, call_id: str, handoff_id: str, dial_status: str) -> None:
        body = DialResultRequest(call_id=call_id, handoff_id=handoff_id, dial_status=dial_status)
        with contextlib.suppress(httpx.HTTPError):
            await self._http.post("/session/transfer-result", json=body.model_dump())
