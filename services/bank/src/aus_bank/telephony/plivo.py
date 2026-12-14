"""Plivo Transfer API. Phase 5.

Order matters (docs/research/telephony.md): call the Transfer API with an aleg_url that
returns <Dial>, then the agent closes its audio stream. Plivo holds the transfer until the
stream has ended, then fetches aleg_url and rings the desk. Closing the stream before the
Transfer API call would run the answer XML on to <Hangup/> and drop the caller (decisions 74
and 79).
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
