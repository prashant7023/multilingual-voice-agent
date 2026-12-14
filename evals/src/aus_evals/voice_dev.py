"""Talk to the agent by voice in the browser, with the real pipeline, data and control layer.

    uv run poe voice                 # then open http://localhost:7860/client and allow the mic
    VOICE_CUSTOMER=CIF0000002 uv run poe voice

The bank runs in this process (as for the text chat). The caller is a demo customer, so you can
verify by saying their date of birth (printed at start-up) or their debit card's last 4 digits.
Browser audio is 16 kHz; the phone line uses 8 kHz with the same pipeline.
"""

import os
import sys
import uuid
from contextlib import AsyncExitStack

from loguru import logger
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.transports.base_transport import TransportParams

from aus_agent.bank_client import BankClient
from aus_agent.bot import run_call
from aus_agent.config import get_settings
from aus_agent.voice.call import VoiceCall
from aus_evals.local import CONSOLE_PORT, customers, local_bank
from aus_shared.events import CallChannel

BROWSER_SAMPLE_RATE = 16000
_stack = AsyncExitStack()
_bank: BankClient | None = None


async def _shared_bank() -> BankClient:
    """One in-process bank for every browser call in this dev server."""
    global _bank
    if _bank is None:
        _bank = await _stack.enter_async_context(local_bank(serve_port=CONSOLE_PORT))
    return _bank


def _caller() -> tuple[str, str]:
    cif = os.environ.get("VOICE_CUSTOMER", "CIF0000001")
    c = customers()[cif]
    logger.info(f"Calling as {cif} {c.name} (SIMULATED). Verify with date of birth "
                f"{c.dob:%d %B %Y} or debit card ending {c.debit_card.last4}.")  # fmt: skip
    return cif, c.mobile


async def bot(runner_args: RunnerArguments) -> None:
    """Called by Pipecat's development runner for each browser session."""
    bank = await _shared_bank()
    _, mobile = _caller()
    transport = await create_transport(
        runner_args,
        {
            "webrtc": lambda: TransportParams(
                audio_in_enabled=True,
                audio_out_enabled=True,
                audio_in_sample_rate=BROWSER_SAMPLE_RATE,
                audio_out_sample_rate=BROWSER_SAMPLE_RATE,
            )
        },
    )
    call = VoiceCall(bank, get_settings(), f"web-{uuid.uuid4().hex[:10]}", mobile,
                     CallChannel.BROWSER, sample_rate=BROWSER_SAMPLE_RATE)  # fmt: skip
    await run_call(call, transport)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    from pipecat.runner.run import main as run_main

    if "-t" not in sys.argv and "--transport" not in sys.argv:
        sys.argv += ["-t", "webrtc"]
    run_main()


if __name__ == "__main__":
    main()
