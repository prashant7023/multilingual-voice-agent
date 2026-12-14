"""Run a scripted phone call through the real voice pipeline, no phone needed.

    uv run poe voice-sim                      # personal-balance journey in Hinglish
    uv run poe voice-sim -- --script block    # lost-card block journey

Starts the agent server in-process (bank in-process too), connects the phone simulator, and
prints each agent reply's transcript and its latency (end of caller speech -> first audio).
"""

import argparse
import asyncio
import logging
import statistics
import sys

import uvicorn

from aus_agent.config import get_settings
from aus_agent.server import app as agent_app
from aus_evals.local import card_state, customers, local_bank, restore
from aus_evals.plivo_sim.sim import PhoneSim
from aus_shared.events import CallChannel

PORT = 8765
SCRIPTS = {
    "balance": [("say", "Mera account balance kitna hai?"), ("key", "{dob}#"),
                ("say", "Digital wala."), ("say", "Aur meri FD kab mature hogi?")],
    "block": [("say", "Mera debit card kho gaya hai, please block kar do."), ("key", "{dob}#"),
              ("say", "Haan, kar do.")],
    "rate": [("say", "Ek saal ki FD par interest rate kitna hai?")],
    "bye": [("say", "Ek saal ki FD par interest rate kitna hai?"),
            ("say", "Theek hai, baad mein baat karte hain. Bye.")],
    # The simulated call has no real Plivo call, so the transfer is refused: this checks the
    # 'couldn't connect you' path end to end. The real transfer needs a real call.
    "human": [("say", "Mujhe kisi insaan se baat karni hai, please connect kar do.")],
}  # fmt: skip


async def main_async(args: argparse.Namespace) -> int:
    settings = get_settings()
    key = settings.sarvam_api_key.get_secret_value()
    c = customers()[args.customer]
    await asyncio.to_thread(restore, [args.customer])
    async with local_bank() as bank:
        agent_app.state.bank = bank
        agent_app.state.call_channel = CallChannel.EVAL_AUDIO  # recorded as eval traffic
        server = uvicorn.Server(uvicorn.Config(agent_app, port=PORT, log_level="warning",
                                               ws="websockets"))  # fmt: skip
        serve = asyncio.create_task(server.serve())
        while not server.started:  # noqa: ASYNC110 - uvicorn exposes a flag, not an event
            await asyncio.sleep(0.1)
        sim = PhoneSim(f"http://127.0.0.1:{PORT}", c.mobile, key)
        try:
            greeting = await sim.connect()
            print(f"AGENT ({greeting.seconds:.1f}s audio): {greeting.transcript}\n")
            for kind, text in SCRIPTS[args.script]:
                text = text.replace("{dob}", c.dob.strftime("%d%m%Y"))
                if kind == "say":
                    print(f"CALLER: {text}")
                    turn = await sim.say(text)
                else:
                    print("CALLER: [keypad]")
                    turn = await sim.keypad(text)
                lat = f"{turn.latency_ms:.0f} ms" if turn.latency_ms is not None else "no reply"
                print(f"AGENT [{lat}, {turn.seconds:.1f}s audio]: {turn.transcript}\n")
            if sim.closed_at is not None:
                after = sim.closed_at - (sim.last_audio_at or sim.closed_at)
                print(f"Agent hung up {after:+.1f} s after its last audio finished playing.")
            else:
                print("Line still open after the script (the agent did not hang up).")
        finally:
            await sim.hang_up()
            await asyncio.sleep(1.0)
            server.should_exit = True
            await serve
    spoken = [t.latency_ms for t in sim.turns[1:] if t.latency_ms is not None]
    if spoken:
        print(f"Latency over {len(spoken)} turns: p50 {statistics.median(spoken):.0f} ms, "
              f"max {max(spoken):.0f} ms")  # fmt: skip
    if args.script == "block":
        print(
            "Debit card now:", (await asyncio.to_thread(card_state, args.customer))["debit_status"]
        )
    await asyncio.to_thread(restore, [args.customer])
    return 0


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    logging.disable(logging.WARNING)
    p = argparse.ArgumentParser(prog="voice-sim")
    p.add_argument("--script", choices=list(SCRIPTS), default="balance")
    p.add_argument("--customer", default="CIF0000001")
    raise SystemExit(asyncio.run(main_async(p.parse_args())))


if __name__ == "__main__":
    main()
