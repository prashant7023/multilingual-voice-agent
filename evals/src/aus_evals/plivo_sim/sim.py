"""A phone line, simulated: speaks the Plivo/Vobiz streaming protocol to the agent's real
WebSocket endpoint, so the whole voice pipeline is exercised without a phone.

- Caller lines are synthesised once with a Sarvam voice and cached as 8 kHz audio.
- Audio is streamed in real time as 20 ms mu-law frames, with silence between turns, the way a
  phone line sends it. Keypad presses go as `dtmf` events.
- The agent's audio (`playAudio`) is collected per turn, timed from the end of the caller's
  speech to its first audio, and transcribed with Sarvam speech-to-text.
"""

import asyncio
import base64
import hashlib
import io
import json
import time
import uuid
import warnings
import wave
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import websockets

with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    import audioop  # in the standard library until Python 3.13

SAMPLE_RATE = 8000
FRAME_BYTES = 160  # 20 ms of 8 kHz mu-law
SILENCE = b"\xff" * FRAME_BYTES
CLIP_DIR = Path(__file__).resolve().parents[3] / "audio" / "clips"
SARVAM = "https://api.sarvam.ai"


@dataclass
class AgentTurn:
    latency_ms: float | None
    audio: bytearray = field(default_factory=bytearray)
    transcript: str = ""

    @property
    def seconds(self) -> float:
        return len(self.audio) / SAMPLE_RATE


async def caller_audio(text: str, api_key: str, voice: str = "shubh_enhi_banking") -> bytes:
    """Mu-law 8 kHz audio of the caller's line, synthesised once and cached on disk."""
    CLIP_DIR.mkdir(parents=True, exist_ok=True)
    path = CLIP_DIR / f"{hashlib.sha1(f'{voice}|{text}'.encode()).hexdigest()[:16]}.ulaw"
    if path.exists():
        return path.read_bytes()
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(f"{SARVAM}/text-to-speech", headers={"api-subscription-key": api_key},
                              json={"text": text, "target_language_code": "hi-IN",
                                    "model": "bulbul:v4-flash", "speaker": voice,
                                    "speech_sample_rate": SAMPLE_RATE})  # fmt: skip
        r.raise_for_status()
    with wave.open(io.BytesIO(base64.b64decode(r.json()["audios"][0]))) as w:
        pcm = w.readframes(w.getnframes())
    ulaw = audioop.lin2ulaw(pcm, 2)
    path.write_bytes(ulaw)
    return ulaw


async def transcribe(ulaw: bytes, api_key: str) -> str:
    if len(ulaw) < SAMPLE_RATE // 4:
        return ""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(audioop.ulaw2lin(bytes(ulaw), 2))
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(f"{SARVAM}/speech-to-text", headers={"api-subscription-key": api_key},
                              files={"file": ("agent.wav", buf.getvalue(), "audio/wav")},
                              data={"model": "saaras:v4", "mode": "codemix",
                                    "language_code": "hi-IN"})  # fmt: skip
    return r.json().get("transcript", "") if r.status_code == 200 else f"[stt {r.status_code}]"


class PhoneSim:
    def __init__(self, base_url: str, caller_number: str | None, sarvam_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.caller_number = caller_number
        self.key = sarvam_key
        self.call_id = str(uuid.uuid4())
        self.stream_id = str(uuid.uuid4())
        self._outgoing: asyncio.Queue[bytes] = asyncio.Queue()
        self._incoming: list[tuple[float, bytes]] = []
        self._ws = None
        self._tasks: list[asyncio.Task] = []
        self.turns: list[AgentTurn] = []
        self.closed_at: float | None = None  # when the agent closed the line
        self.last_audio_at: float | None = None

    async def connect(self) -> AgentTurn:
        """Answer URL, then the stream. Returns the greeting."""
        async with httpx.AsyncClient() as client:
            r = await client.post(f"{self.base_url}/plivo/answer",
                                  data={"CallUUID": self.call_id, "From": self.caller_number or "",
                                        "To": "918064272173"})  # fmt: skip
            r.raise_for_status()
        ws_url = self.base_url.replace("http", "ws", 1) + "/plivo/ws"
        self._ws = await websockets.connect(ws_url, max_size=None)
        await self._ws.send(json.dumps({
            "event": "start", "sequenceNumber": 0,
            "start": {"callId": self.call_id, "streamId": self.stream_id, "accountId": "SIM",
                      "tracks": ["inbound"],
                      "mediaFormat": {"encoding": "audio/x-mulaw", "sampleRate": SAMPLE_RATE}},
            "extra_headers": "",
        }))  # fmt: skip
        self._tasks = [
            asyncio.create_task(self._send_loop()),
            asyncio.create_task(self._recv_loop()),
        ]
        return await self._agent_turn(time.monotonic())

    async def say(self, text: str) -> AgentTurn:
        audio = await caller_audio(text, self.key)
        for i in range(0, len(audio), FRAME_BYTES):
            await self._outgoing.put(audio[i : i + FRAME_BYTES].ljust(FRAME_BYTES, b"\xff"))
        await self._outgoing.join()  # wait until the last frame has gone out
        return await self._agent_turn(time.monotonic())

    async def keypad(self, digits: str) -> AgentTurn:
        for d in digits:
            await self._ws.send(json.dumps({"event": "dtmf", "streamId": self.stream_id,
                                            "dtmf": {"track": "inbound", "digit": d}}))  # fmt: skip
            await asyncio.sleep(0.15)
        return await self._agent_turn(time.monotonic())

    async def hang_up(self) -> None:
        for t in self._tasks:
            t.cancel()
        if self._ws and self.closed_at is None:
            try:
                await self._ws.send(json.dumps({"event": "stop", "streamId": self.stream_id}))
            except websockets.ConnectionClosed:
                pass
            finally:
                await self._ws.close()

    # --- internals -------------------------------------------------------------------
    async def _agent_turn(
        self, since: float, quiet: float = 3.5, max_wait: float = 30.0
    ) -> AgentTurn:
        """Collect the agent's audio after `since` until it has been quiet for `quiet` seconds."""
        start = time.monotonic()
        first: float | None = None
        while time.monotonic() - start < max_wait:
            await asyncio.sleep(0.1)
            later = [t for t, _ in self._incoming if t >= since]
            if later:
                first = first or later[0]
                if time.monotonic() - later[-1] >= quiet:
                    break
        audio = bytearray(b"".join(chunk for t, chunk in self._incoming if t >= since))
        self._incoming = [(t, c) for t, c in self._incoming if t < since]
        turn = AgentTurn(latency_ms=(first - since) * 1000 if first else None, audio=audio)
        turn.transcript = await transcribe(audio, self.key)
        self.turns.append(turn)
        return turn

    async def _send_loop(self) -> None:
        next_at = time.monotonic()
        while True:
            try:
                frame = self._outgoing.get_nowait()
                from_queue = True
            except asyncio.QueueEmpty:
                frame, from_queue = SILENCE, False
            try:
                await self._ws.send(json.dumps({
                    "event": "media", "streamId": self.stream_id,
                    "media": {"track": "inbound", "timestamp": str(int(time.time() * 1000)),
                              "chunk": 0, "payload": base64.b64encode(frame).decode()},
                }))  # fmt: skip
            except websockets.ConnectionClosed:
                return  # the agent hung up
            if from_queue:
                self._outgoing.task_done()
            next_at += 0.02
            await asyncio.sleep(max(0.0, next_at - time.monotonic()))

    async def _recv_loop(self) -> None:
        try:
            async for raw in self._ws:
                msg = json.loads(raw)
                if msg.get("event") == "playAudio":
                    audio = base64.b64decode(msg["media"]["payload"])
                    self._incoming.append((time.monotonic(), audio))
                    if audio.strip(b"\xff\x7f"):  # speech, not the silence sent at the end
                        start = max(time.monotonic(), self.last_audio_at or 0.0)
                        self.last_audio_at = start + len(audio) / SAMPLE_RATE
                elif msg.get("event") == "clearAudio":
                    self._incoming.append((time.monotonic(), b""))
        except websockets.ConnectionClosed:
            pass
        self.closed_at = time.monotonic()
