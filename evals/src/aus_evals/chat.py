"""Talk to the agent in the terminal: the brain, the control layer and the real data, no audio.

    uv run poe chat                         # caller CIF0000001 (a demo customer)
    uv run poe chat -- --customer CIF0000002
    uv run poe chat -- --number 9000000001  # an unregistered caller
    uv run poe chat -- --provider google

While chatting:
    #23041987     keypad entry (verification digits, one-time codes, or 1 / 2 to confirm)
    /sms          show the simulated SMS inbox (one-time codes appear here)
    /tools        toggle printing the tool calls
    /quit         end the call
"""

import argparse
import asyncio
import sys
import uuid

from aus_agent.brain.agent import TextAgent
from aus_agent.brain.llm import ChatLLM
from aus_agent.config import LLMProvider, get_settings
from aus_agent.translate import translator_for
from aus_bank.sms_inbox import inbox
from aus_evals.local import customers, local_bank
from aus_shared.events import CallChannel

DIM, BOLD, RESET = "\033[2m", "\033[1m", "\033[0m"


async def run(args: argparse.Namespace) -> None:
    people = customers()
    number = args.number
    cif = None
    if number is None:
        cif = args.customer
        c = people[cif]
        number = c.mobile
        print(f"{DIM}Calling as {cif} {c.name} (SIMULATED). Date of birth for the keypad: "
              f"#{c.dob:%d%m%Y}; debit card ends {c.debit_card.last4}.{RESET}")  # fmt: skip
    llm = ChatLLM(get_settings(), LLMProvider(args.provider) if args.provider else None)
    print(f"{DIM}LLM: {llm.label}{RESET}\n")
    show_tools = True
    async with local_bank() as bank:
        agent = TextAgent(
            bank,
            llm,
            f"chat-{uuid.uuid4().hex[:10]}",
            number,
            CallChannel.EVAL_TEXT,
            translator_for(get_settings()),
        )
        print(f"{BOLD}Agent:{RESET} {await agent.start()}\n")
        while not agent.state.ended:
            try:
                line = await asyncio.to_thread(input, "You: ")
            except (EOFError, KeyboardInterrupt):
                break
            line = line.strip()
            if not line:
                continue
            if line == "/quit":
                break
            if line == "/tools":
                show_tools = not show_tools
                continue
            if line == "/sms":
                for m in inbox.for_customer(cif):
                    print(f"{DIM}  {m.body}{RESET}")
                continue
            reply = await (agent.keypad(line[1:]) if line.startswith("#") else agent.say(line))
            turn = agent.turns[-1]
            if show_tools:
                for t in turn.tools:
                    print(f"{DIM}  [{t.name} {t.args} -> {t.status}"
                          f"{' ' + t.reason if t.reason else ''}]{RESET}")  # fmt: skip
                for sentence, reasons in turn.blocked:
                    print(f"{DIM}  [guard blocked: {', '.join(reasons)}: {sentence!r}]{RESET}")
                if turn.llm_ms:
                    print(f"{DIM}  [llm {', '.join(f'{ms:.0f}' for ms in turn.llm_ms)} ms]{RESET}")
            print(f"{BOLD}Agent:{RESET} {reply}\n")
        await agent.end()
        print(f"{DIM}Call ended. Interaction {agent.interaction_id}.{RESET}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)  # Devanagari; no buffering
    p = argparse.ArgumentParser(prog="aus-chat", description="Text chat with AU Saathi")
    p.add_argument("--customer", default="CIF0000001")
    p.add_argument("--number", help="call from this number instead (e.g. unregistered)")
    p.add_argument("--provider", choices=[x.value for x in LLMProvider])
    asyncio.run(run(p.parse_args()))


if __name__ == "__main__":
    main()
