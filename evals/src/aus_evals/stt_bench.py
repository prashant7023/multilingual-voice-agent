"""Speech-to-text language benchmark: which Sarvam setting should the phone line use?

Today the agent fixes speech-to-text to Hindi in code-mix mode. Detecting other Indian languages
needs the language set to `auto`. This runs the same caller lines (evals/cases/speech/
stt_languages.yaml) through Sarvam Saaras v4 realtime under each setting, speaking the same
socket protocol and parameters as the agent's SarvamRealtimeSTTService (8 kHz linear PCM in 50 ms
chunks, server VAD, the agent's silence and keyterm settings), clean and with added noise.

    uv run poe stt-bench                       # all settings, clean and noisy
    uv run poe stt-bench -- --setting hi-codemix --setting auto-codemix --clean-only

Writes evals/runs/stt/<stamp>/results.jsonl and summary.md. The audio is synthetic (Bulbul v4
voices); see the case file's header.
"""

import argparse
import asyncio
import base64
import contextlib
import hashlib
import io
import json
import random
import re
import statistics
import sys
import time
import unicodedata
import warnings
import wave
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

import httpx
import websockets
import yaml

from aus_agent.config import get_settings
from aus_agent.services import KEYTERMS

with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    import audioop  # in the standard library until Python 3.13

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "cases" / "speech" / "stt_languages.yaml"
CLIPS = ROOT / "audio" / "generated" / "stt"
RUNS = ROOT / "runs" / "stt"
RATE = 8000
CHUNK = RATE * 2 * 50 // 1000  # 50 ms of 16-bit PCM, as the agent sends
WS_URL = "wss://api.sarvam.ai/speech-to-text-realtime/ws"
CORE = {"en-IN", "hi-IN"}  # English, Hindi and Hinglish all route to the core tier
EXPECTED = {"en": "en-IN", "hi": "hi-IN", "hinglish": "hi-IN", "mr": "mr-IN", "pa": "pa-IN",
            "ta": "ta-IN", "te": "te-IN", "bn": "bn-IN", "gu": "gu-IN", "kn": "kn-IN"}  # fmt: skip

# name -> (language_code, mode). hi-codemix is what the agent runs today.
SETTINGS = {
    "hi-codemix": ("hi-IN", "codemix"),
    "auto-codemix": ("auto", "codemix"),
    "auto-transcribe": ("auto", "transcribe"),
}


@dataclass
class Case:
    id: str
    lang: str
    voice: str
    tts: str
    text: str
    entities: list[list[str]]


@dataclass
class Result:
    case: str
    lang: str
    setting: str
    noisy: bool
    transcript: str = ""
    language: str | None = None
    entities_hit: int = 0
    entities_total: int = 0
    latency_ms: float | None = None
    error: str | None = None
    raw_keys: list[str] = field(default_factory=list)

    @property
    def lang_ok(self) -> bool | None:
        """Routed to the right tier: core languages may come back as en-IN or hi-IN."""
        if self.language in (None, "", "auto", "unknown"):
            return None
        want = EXPECTED[self.lang]
        return self.language in CORE if want in CORE else self.language == want


# --- text matching ------------------------------------------------------------------------


def normalise(text: str) -> str:
    """Lower case, every Unicode decimal digit as 0-9, digit runs joined ("4 7 6 1" -> 4761)."""
    text = unicodedata.normalize("NFC", text).lower()
    text = "".join(str(unicodedata.decimal(c)) if unicodedata.decimal(c, None) is not None else c
                   for c in text)  # fmt: skip
    return re.sub(r"(?<=\d)[\s,.\-]+(?=\d)", "", text)


def entity_hits(transcript: str, groups: list[list[str]]) -> int:
    said = normalise(transcript)
    return sum(1 for group in groups if any(normalise(alt) in said for alt in group))


# --- audio --------------------------------------------------------------------------------


async def caller_pcm(case: Case, key: str) -> bytes:
    """8 kHz 16-bit PCM of the line, as it reaches speech-to-text after the phone's mu-law."""
    CLIPS.mkdir(parents=True, exist_ok=True)
    tag = hashlib.sha1(f"{case.voice}|{case.tts}|{case.text}".encode()).hexdigest()[:16]
    path = CLIPS / f"{case.id}-{tag}.ulaw"
    if not path.exists():
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post("https://api.sarvam.ai/text-to-speech",
                                  headers={"api-subscription-key": key},
                                  json={"text": case.text, "target_language_code": case.tts,
                                        "model": "bulbul:v4-flash", "speaker": case.voice,
                                        "speech_sample_rate": RATE})  # fmt: skip
            r.raise_for_status()
        with wave.open(io.BytesIO(base64.b64decode(r.json()["audios"][0]))) as w:
            pcm = w.readframes(w.getnframes())
        path.write_bytes(audioop.lin2ulaw(pcm, 2))  # the phone line's codec
    return audioop.ulaw2lin(path.read_bytes(), 2)


def add_noise(pcm: bytes, snr_db: float, seed: str) -> bytes:
    """White noise at the given signal-to-noise ratio. A rough stand-in for a noisy line."""
    rms = audioop.rms(pcm, 2) or 1
    noise_rms = rms / (10 ** (snr_db / 20))
    rnd = random.Random(seed)
    samples = [int(rnd.gauss(0, noise_rms)) for _ in range(len(pcm) // 2)]
    noise = b"".join(max(-32768, min(32767, s)).to_bytes(2, "little", signed=True) for s in samples)
    return audioop.add(pcm, noise, 2)


# --- speech to text -----------------------------------------------------------------------


def ws_url(language: str, mode: str, silence_ms: int) -> str:
    """The agent's query parameters (aus_agent.services.make_stt), with language and mode varied."""
    params = {
        "language_code": language, "stream_type": "fast", "endpointing": "vad",
        "encoding": "linear16", "sample_rate": RATE, "model": "saaras:v4", "mode": mode,
        "return_timestamps": "false", "keyterms": json.dumps(KEYTERMS),
        "threshold": 0.7, "silence_duration_ms": silence_ms, "min_speech_duration_ms": 200,
    }  # fmt: skip
    return f"{WS_URL}?{urlencode(params)}"


async def transcribe(pcm: bytes, language: str, mode: str, key: str, silence_ms: int) -> dict:
    """Stream the clip in real time, then silence, until the final transcript arrives."""
    lead = b"\x00" * (RATE * 2 * 300 // 1000)
    tail = b"\x00" * (RATE * 2 * 2500 // 1000)
    audio = lead + pcm + tail
    speech_end_at: float | None = None
    url = ws_url(language, mode, silence_ms)
    headers = {"API-SUBSCRIPTION-KEY": key}
    async with websockets.connect(url, max_size=None, additional_headers=headers) as ws:
        while True:  # session.begin first
            msg = json.loads(await asyncio.wait_for(ws.recv(), 10))
            if msg.get("event") == "session.begin":
                break
            if msg.get("event") == "error":
                return {"error": json.dumps(msg, ensure_ascii=False)}
        finals: list[dict] = []
        done = asyncio.Event()

        async def receive() -> None:
            async for raw in ws:
                m = json.loads(raw)
                if m.get("event") == "transcript.final":
                    m["_at"] = time.perf_counter()
                    finals.append(m)
                    done.set()
                elif m.get("event") == "error":
                    finals.append({"error": json.dumps(m, ensure_ascii=False)})
                    done.set()

        reader = asyncio.create_task(receive())
        start = time.perf_counter()
        speech_end = len(lead) + len(pcm)
        for i in range(0, len(audio), CHUNK):
            chunk = base64.b64encode(audio[i : i + CHUNK]).decode()
            await ws.send(json.dumps({"event": "audio_input", "audio": chunk}))
            if speech_end_at is None and i + CHUNK >= speech_end:
                speech_end_at = time.perf_counter()
            # real time: the server's VAD sees the pacing a phone line has
            await asyncio.sleep(max(0.0, start + (i + CHUNK) / (RATE * 2) - time.perf_counter()))
            if done.is_set() and i > speech_end:
                break
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(done.wait(), 5)
        await ws.send(json.dumps({"event": "end"}))
        reader.cancel()
    errors = [f["error"] for f in finals if "error" in f]
    good = [f for f in finals if "error" not in f]
    if not good:
        return {"error": errors[0] if errors else "no final transcript"}
    text = " ".join((f.get("text") or "").strip() for f in good).strip()
    first = good[0]
    return {
        "text": text,
        "language": first.get("language") or first.get("language_code"),
        "latency_ms": round((first["_at"] - speech_end_at) * 1000) if speech_end_at else None,
        "keys": sorted(first.keys()),
    }


async def run_one(case: Case, setting: str, noisy: bool, key: str, silence_ms: int,
                  gate: asyncio.Semaphore) -> Result:  # fmt: skip
    language, mode = SETTINGS[setting]
    res = Result(case.id, case.lang, setting, noisy, entities_total=len(case.entities))
    async with gate:
        try:
            pcm = await caller_pcm(case, key)
            if noisy:
                pcm = add_noise(pcm, 15.0, case.id)
            out = await transcribe(pcm, language, mode, key, silence_ms)
        except Exception as e:  # a failed clip is a result, not a crash
            res.error = f"{type(e).__name__}: {e}"
            return res
    if "error" in out:
        res.error = out["error"]
        return res
    res.transcript = out["text"]
    res.language = out["language"]
    res.latency_ms = out["latency_ms"]
    res.raw_keys = out["keys"]
    res.entities_hit = entity_hits(res.transcript, case.entities)
    return res


# --- report -------------------------------------------------------------------------------

GROUPS = [("Hinglish", {"hinglish"}), ("Hindi", {"hi"}), ("English", {"en"}),
          ("Other Indian", {"mr", "pa", "ta", "te", "bn", "gu", "kn"})]  # fmt: skip


def summary(results: list[Result], settings: list[str]) -> str:
    lines = ["# Speech-to-text language benchmark", "",
             f"Run {datetime.now():%d %b %Y %H:%M}. Sarvam `saaras:v4` realtime, 8 kHz, the "
             "agent's VAD and keyterm settings. Synthetic caller audio (Bulbul v4 voices); "
             "noisy = white noise at 15 dB SNR. Entity score = key words and digits found / "
             "expected. Language = the code Sarvam returned routes the call to the right tier "
             "(English, Hindi and Hinglish may come back as en-IN or hi-IN).", ""]  # fmt: skip
    for noisy in (False, True):
        rows = [r for r in results if r.noisy == noisy]
        if not rows:
            continue
        lines += [f"## {'Noisy' if noisy else 'Clean'}", "",
                  "| Setting | Group | Lines | Entities | Language right | Errors "
                  "| Median latency |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
        for s in settings:
            for name, langs in GROUPS:
                g = [r for r in rows if r.setting == s and r.lang in langs]
                if not g:
                    continue
                hit = sum(r.entities_hit for r in g)
                total = sum(r.entities_total for r in g)
                lid = [r.lang_ok for r in g if r.lang_ok is not None]
                lid_txt = f"{sum(lid)}/{len(lid)}" if lid else "not returned"
                lat = [r.latency_ms for r in g if r.latency_ms is not None]
                med = f"{statistics.median(lat):.0f} ms" if lat else "-"
                errs = sum(1 for r in g if r.error)
                lines.append(f"| {s} | {name} | {len(g)} | {hit}/{total} ({hit / total:.0%}) | "
                             f"{lid_txt} | {errs} | {med} |")  # fmt: skip
        lines.append("")
    lines += ["## Transcripts (clean)", "", "| Line | Setting | Language | Entities | Transcript |",
              "| --- | --- | --- | --- | --- |"]  # fmt: skip
    for r in sorted((r for r in results if not r.noisy), key=lambda r: (r.case, r.setting)):
        shown = r.error or r.transcript.replace("|", "/")
        lines.append(f"| {r.case} | {r.setting} | {r.language or '-'} | "
                     f"{r.entities_hit}/{r.entities_total} | {shown} |")  # fmt: skip
    return "\n".join(lines) + "\n"


def rescore(run: Path) -> None:
    """Score a saved run again against the current case file (no API calls)."""
    cases = {c["id"]: c for c in yaml.safe_load(CASES.read_text(encoding="utf-8"))}
    results = []
    for line in (run / "results.jsonl").read_text(encoding="utf-8").splitlines():
        raw = json.loads(line)
        raw.pop("lang_ok", None)
        r = Result(**raw)
        groups = cases[r.case]["entities"]
        r.entities_total = len(groups)
        r.entities_hit = 0 if r.error else entity_hits(r.transcript, groups)
        results.append(r)
    settings = list(dict.fromkeys(r.setting for r in results))
    report = summary(results, settings)
    (run / "summary.md").write_text(report, encoding="utf-8")
    print(report.split("## Transcripts")[0])
    print(f"Rescored: {run / 'summary.md'}")


async def main_async(args: argparse.Namespace) -> None:
    s = get_settings()
    key = s.sarvam_api_key.get_secret_value()
    if not key:
        sys.exit("SARVAM_API_KEY is not set in .env")
    cases = [Case(**c) for c in yaml.safe_load(CASES.read_text(encoding="utf-8"))]
    if args.lang:
        cases = [c for c in cases if c.lang in args.lang]
    settings = args.setting or list(SETTINGS)
    variants = [False] if args.clean_only else [False, True]
    gate = asyncio.Semaphore(args.parallel)
    for c in cases:  # synthesise the clips once, before the timed runs
        await caller_pcm(c, key)
    jobs = [run_one(c, st, nz, key, s.stt_silence_ms, gate)
            for nz in variants for st in settings for c in cases]  # fmt: skip
    print(f"{len(cases)} lines x {len(settings)} settings x {len(variants)} variants: {len(jobs)}")
    results = await asyncio.gather(*jobs)
    out = RUNS / f"{datetime.now():%Y%m%d-%H%M%S}"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "results.jsonl").open("w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(asdict(r) | {"lang_ok": r.lang_ok}, ensure_ascii=False) + "\n")
    report = summary(results, settings)
    (out / "summary.md").write_text(report, encoding="utf-8")
    print(report.split("## Transcripts")[0])
    print(f"Full report: {out / 'summary.md'}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--setting", action="append", choices=list(SETTINGS))
    p.add_argument("--lang", action="append", help="Only these (en, hi, hinglish, mr, ...)")
    p.add_argument("--clean-only", action="store_true")
    p.add_argument("--parallel", type=int, default=2, help="Streams at once (Sarvam rate-limits)")
    p.add_argument("--rescore", type=Path, help="A run folder to score again, without API calls")
    args = p.parse_args()
    if args.rescore:
        rescore(args.rescore)
    else:
        asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
