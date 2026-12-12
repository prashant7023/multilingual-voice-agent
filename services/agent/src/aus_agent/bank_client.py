"""HTTP client for the bank service. The agent's only route to bank data."""

import contextlib
from typing import Any

import httpx

from aus_shared.api import (
    AgentEventRequest,
    KeypadRequest,
    KeypadResponse,
    SessionEndRequest,
    SessionStartRequest,
    SessionStartResponse,
    ToolCallRequest,
    TurnEvidence,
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

    async def start_session(
        self, call_id: str, caller_number: str | None, channel: CallChannel
    ) -> SessionStartResponse:
        body = SessionStartRequest(call_id=call_id, caller_number=caller_number, channel=channel)
        r = await self._http.post("/session/start", json=body.model_dump(mode="json"))
        r.raise_for_status()
        return SessionStartResponse.model_validate(r.json())

    async def end_session(self, call_id: str, disposition: Disposition) -> None:
        body = SessionEndRequest(call_id=call_id, disposition=disposition)
        r = await self._http.post("/session/end", json=body.model_dump(mode="json"))
        r.raise_for_status()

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
