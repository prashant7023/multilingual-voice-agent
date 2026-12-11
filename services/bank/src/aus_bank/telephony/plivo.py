"""Plivo Transfer API. Phase 5.

Order matters (docs/research/telephony.md): call the Transfer API with an aleg_url that
returns <Dial>, and only then let the agent close the audio stream. The agent's serializer
runs with auto_hang_up=False so closing the stream does not hang up the call.
"""


async def transfer_call(call_uuid: str, aleg_url: str) -> None:
    raise NotImplementedError("Phase 5")
