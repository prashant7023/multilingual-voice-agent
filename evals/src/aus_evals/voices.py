"""Voice audition: speak one AU Saathi line in several Sarvam voices, as the phone will sound.

    poe voices                       # the shortlist, at the configured pace
    poe voices --pace 1.2            # try another speed
    poe voices --voices ritu_hi_banking simran_enhi_customer

Files are written as 8 kHz WAV (phone quality) to evals/audio/voices/, which git ignores.
Pick one, then set SARVAM_VOICE (and SARVAM_PACE if you changed it) in .env.
"""

import argparse
import asyncio
import base64
import io
import wave
from pathlib import Path

import httpx

from aus_agent.config import AgentSettings

OUT_DIR = Path(__file__).resolve().parents[2] / "audio" / "voices"
SARVAM = "https://api.sarvam.ai"
SAMPLE_RATE = 8000

# Female voices only: the server's Hindi sentences use feminine forms ("कर सकती हूँ").
SHORTLIST = [
    "simran_enhi_banking_expressive",
    "simran_enhi_customer",
    "ishita_enhi_customer",
    "ishita_enhi_customer_expressive",
    "shalini_enhi_customer",
    "ritu_hi_banking",
    "sanchita_hi_banking",
    "ishita_hi_banking",
    "aparna_hi_customer",
    "ritu_hi_customer_warm",
    "chaitra_hi_customer",
    "aarti_hi_customer",
    "kavya_hi_conversational",
    "shreya_hi_conversational",
    "simran_hi_assistant",
]

LINE = (
    "नमस्ते! मैं AU Saathi हूँ, AU Small Finance Bank की AI assistant. "
    "आपके savings account का balance ₹2,05,023 है। क्या मैं और कुछ मदद कर सकती हूँ?"
)


async def speak(client: httpx.AsyncClient, key: str, voice: str, pace: float) -> Path | str:
    r = await client.post(
        f"{SARVAM}/text-to-speech",
        headers={"api-subscription-key": key},
        json={
            "text": LINE,
            "target_language_code": "hi-IN",
            "model": "bulbul:v4-flash",
            "speaker": voice,
            "pace": pace,
            "speech_sample_rate": SAMPLE_RATE,
        },
    )
    if r.status_code != 200:
        return f"{voice}: HTTP {r.status_code} {r.text[:120]}"
    with wave.open(io.BytesIO(base64.b64decode(r.json()["audios"][0]))) as w:
        params, pcm = w.getparams(), w.readframes(w.getnframes())
    path = OUT_DIR / f"{voice}_pace{pace:g}.wav"
    with wave.open(str(path), "wb") as out:
        out.setparams(params)
        out.writeframes(pcm)
    return path


async def main() -> None:
    settings = AgentSettings()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pace", type=float, default=settings.sarvam_pace)
    parser.add_argument("--voices", nargs="+", default=SHORTLIST)
    args = parser.parse_args()

    key = settings.sarvam_api_key.get_secret_value()
    if not key:
        raise SystemExit("SARVAM_API_KEY is not set in .env")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=60) as client:
        results = await asyncio.gather(*(speak(client, key, v, args.pace) for v in args.voices))
    for result in results:
        print(result if isinstance(result, str) else f"wrote {result}")
    print(f"\nCurrent voice: {settings.sarvam_voice} at pace {settings.sarvam_pace}")
    print(
        "Open the folder above, listen, then set SARVAM_VOICE=<name> in .env (no inline comment)."
    )


if __name__ == "__main__":
    asyncio.run(main())
