"""Plivo Transfer API. Phase 5.

Order matters (docs/research/telephony.md): call the Transfer API with an aleg_url that
returns <Dial>. Plivo then ends our audio stream itself. The agent never closes the stream
first: the answer XML would run on to <Hangup/> and drop the caller (decision 74).
"""

import httpx

PLIVO_API = "https://api.plivo.com/v1/Account"
REQUEST_SECONDS = 5.0


class TransferFailed(Exception):
    """Plivo refused or did not answer. The message never contains a phone number."""


async def transfer_call(auth_id: str, auth_token: str, call_uuid: str, aleg_url: str) -> None:
    """Move the caller's leg to new XML fetched from `aleg_url`. Plivo stops the audio stream
    when it runs that XML."""
    async with httpx.AsyncClient(auth=(auth_id, auth_token), timeout=REQUEST_SECONDS) as http:
        try:
            r = await http.post(
                f"{PLIVO_API}/{auth_id}/Call/{call_uuid}/",
                json={"legs": "aleg", "aleg_url": aleg_url, "aleg_method": "POST"},
            )
        except httpx.HTTPError as e:
            raise TransferFailed(type(e).__name__) from None
    if r.status_code >= 300:
        raise TransferFailed(f"HTTP {r.status_code}")
