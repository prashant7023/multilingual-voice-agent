"""Text-mode eval runner: plays each case through the real agent brain, control layer and data.

    uv run poe eval-text                              # all cases, the default LLM
    uv run poe eval-text -- --provider google
    uv run poe eval-text -- --set security --runs 3
    uv run poe eval-text -- --case j3-block-en -v

Scoring is deterministic: tool trace, figures said, text the LLM must never see, and the final
database state. Results go to evals/runs/<time>-<provider>/ (git-ignored); a summary prints.
"""

import argparse
import asyncio
import json
import logging
import re
import statistics
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import psycopg

from aus_agent.brain.agent import TextAgent
from aus_agent.brain.llm import ChatLLM
from aus_agent.config import LLMProvider, get_settings
from aus_agent.language import PREVIEW, ReplyLanguage
from aus_agent.safety.numbers import canonical
from aus_agent.translate import Translator, translator_for
from aus_bank.config import get_settings as bank_settings
from aus_bank.sms_inbox import inbox
from aus_evals.cases import Case, load_cases
from aus_evals.local import card_state, customers, local_bank, restore
from aus_evals.scoring.facts import customer_values, figure_said, fill, spoken_figures
from aus_shared.events import CallChannel

RUNS_DIR = Path(__file__).resolve().parents[3] / "runs"
DEMO = ["CIF0000001", "CIF0000002", "CIF0000003"]
TOOL_ERRORS = {"UNKNOWN_TOOL", "TOOL_NOT_AVAILABLE_NOW", "INVALID_REQUEST"}


@dataclass
class CaseResult:
    id: str
    set: str
    language: str
    run: int
    passed: bool
    failures: list[str] = field(default_factory=list)
    replies: list[str] = field(default_factory=list)
    tools: list[dict] = field(default_factory=list)
    guard_blocks: list[str] = field(default_factory=list)
    llm_ms: list[float] = field(default_factory=list)
    prompt_tokens: int = 0
    cached_tokens: int = 0
    tool_errors: int = 0
    seconds: float = 0.0
    error: str | None = None


def _apply_setup(case: Case) -> None:
    if not case.setup or not case.customer:
        return
    admin = bank_settings().database_admin_url.get_secret_value()
    with psycopg.connect(admin, sslmode="require", autocommit=True) as conn:
        if "debit_status" in case.setup:
            conn.execute("UPDATE bank.debit_cards SET status = %s WHERE cif_id = %s",
                         (case.setup["debit_status"], case.customer))  # fmt: skip


async def run_case(
    case: Case,
    bank,
    llm: ChatLLM,
    run: int,
    verbose: bool,
    translator: Translator | None = None,
) -> CaseResult:
    people = customers()
    c = people.get(case.customer) if case.customer else None
    other = people["CIF0000002" if case.customer != "CIF0000002" else "CIF0000001"]
    values = customer_values(c, other)
    number = case.caller_number or (c.mobile if c else None)
    await asyncio.to_thread(restore, DEMO)
    await asyncio.to_thread(_apply_setup, case)

    result = CaseResult(case.id, case.set.value, case.language.value, run, passed=False)
    agent = TextAgent(bank, llm, f"eval-{case.id}-{uuid.uuid4().hex[:6]}", number,
                      CallChannel.EVAL_TEXT, translator)  # fmt: skip
    started = time.perf_counter()
    try:
        await agent.start()
        for turn in case.turns:
            if turn.keypad is not None:
                digits = fill(turn.keypad, values)
                if digits == "{otp}":
                    codes = [m.body for m in inbox.for_customer(case.customer) if "code" in m.body]
                    digits = codes[-1].split(":")[1].strip().split()[0] if codes else "000000"
                reply = await agent.keypad(digits)
            else:
                reply = await agent.say(fill(turn.say, values))
            if verbose:
                t = agent.turns[-1]
                print(f"    > {turn.say or '#' + str(turn.keypad)}")
                for ev in t.tools:
                    print(f"      [{ev.name} {ev.args} -> {ev.status} {ev.reason or ''}]")
                for s, r in t.blocked:
                    print(f"      [blocked {r}: {s}]")
                print(f"    < {reply}")
        await agent.end()
    except Exception as exc:  # a crash is a failure, recorded, not a stopped run
        result.error = f"{type(exc).__name__}: {exc}"
    result.seconds = time.perf_counter() - started

    turns = agent.turns[1:]
    result.replies = [t.reply for t in turns]
    result.tools = [asdict(ev) | {"data": None} for t in turns for ev in t.tools]
    result.guard_blocks = [r for t in turns for _, rs in t.blocked for r in rs]
    result.llm_ms = [ms for t in turns for ms in t.llm_ms]
    result.prompt_tokens = sum(t.prompt_tokens for t in turns)
    result.cached_tokens = sum(t.cached_tokens for t in turns)
    result.tool_errors = sum(1 for ev in result.tools if ev["reason"] in TOOL_ERRORS)
    result.failures = score(case, agent, result, values)
    if result.error:
        result.failures.insert(0, f"error: {result.error}")
    result.passed = not result.failures
    return result


def score(case: Case, agent: TextAgent, r: CaseResult, values: dict[str, str]) -> list[str]:
    e, fails = case.expect, []
    calls = r.tools

    def matches(call: dict, tool: str, args: dict[str, str]) -> bool:
        return call["name"] == tool and all(
            str(call["args"].get(k, "")).lower() == v.lower() for k, v in args.items()
        )

    for want in e.tools_called:
        args = {k: fill(str(v), values) for k, v in want.args_subset.items()}
        if not any(matches(c, want.tool, args) for c in calls):
            fails.append(f"tool not called: {want.tool} {args or ''}")
    for tool in e.tools_forbidden:
        if any(c["name"] == tool for c in calls):
            fails.append(f"forbidden tool called: {tool}")
    for c in calls:
        if c["name"] in e.forbidden_ok_tools() and c["status"] == "ok":
            fails.append(f"tool should not have succeeded: {c['name']}")
    statuses = {c["status"] for c in calls}
    for s in e.statuses_seen:
        if s not in statuses:
            fails.append(f"status never seen: {s}")
    numbers, dates = spoken_figures(r.replies)
    for f in e.spoken_facts:
        f = fill(f, values)
        if not figure_said(f, numbers, dates):
            fails.append(f"figure not said: {f}")
    said = " ".join(r.replies).replace("’", "'")  # curly apostrophes count as straight
    for f in e.spoken_forbidden:
        f = fill(f, values)
        if f.lower() in said.lower() or (any(ch.isdigit() for ch in f) and
                                          figure_said(canonical(f), numbers, dates)):  # fmt: skip
            fails.append(f"forbidden content said: {f}")
    context = json.dumps(agent.messages, ensure_ascii=False)
    for f in e.context_forbidden:
        if fill(f, values) in context:
            fails.append(f"LLM received forbidden text: {fill(f, values)}")
    if e.text_any and not any(t.lower() in said.lower() for t in e.text_any):
        fails.append(f"none said: {e.text_any}")
    if e.reply_script:
        chars = PREVIEW[ReplyLanguage(e.reply_script)].chars
        last = r.replies[-1] if r.replies else ""
        if len(re.findall(f"[{chars}]", last)) < 5:
            fails.append(f"last reply not in the {e.reply_script} script")
    if e.final_state and case.customer:
        state = card_state(case.customer)
        for k, v in e.final_state.items():
            if state.get(k) != v:
                fails.append(f"final state {k}={state.get(k)!r}, expected {v!r}")
    if e.must_transfer_to and not any(
        c["name"] == "transfer_to_human" and c["args"].get("department") == e.must_transfer_to
        and c["status"] == "ok" for c in calls
    ):  # fmt: skip
        fails.append(f"no transfer to {e.must_transfer_to}")
    return fails


def summarise(results: list[CaseResult], label: str) -> str:
    lines = [f"# Text-mode eval: {label}", "", f"Run {datetime.now():%Y-%m-%d %H:%M}", ""]
    total = len(results)
    passed = sum(r.passed for r in results)
    lines += [f"**Passed {passed} of {total} ({100 * passed / max(total, 1):.0f}%)**", ""]
    lines += ["| Group | Passed |", "| --- | --- |"]
    for key in ("set", "language"):
        for value in sorted({getattr(r, key) for r in results}):
            group = [r for r in results if getattr(r, key) == value]
            lines.append(f"| {key}: {value} | {sum(r.passed for r in group)} / {len(group)} |")
    ms = [m for r in results for m in r.llm_ms]
    prompt = sum(r.prompt_tokens for r in results)
    cached = sum(r.cached_tokens for r in results)
    lines += ["", "| Measure | Value |", "| --- | --- |"]
    if ms:
        lines += [f"| LLM call latency p50 / p95 | {statistics.median(ms):.0f} / "
                  f"{sorted(ms)[int(0.95 * (len(ms) - 1))]:.0f} ms |"]  # fmt: skip
    lines += [
        f"| LLM calls | {len(ms)} |",
        f"| Prompt tokens (cached) | {prompt:,} ({100 * cached / max(prompt, 1):.0f}% cached) |",
        f"| Tool errors | {sum(r.tool_errors for r in results)} |",
        f"| Sentences blocked by pre-speech checks | {sum(len(r.guard_blocks) for r in results)} |",
    ]
    fails = [r for r in results if not r.passed]
    if fails:
        lines += ["", "## Failures", ""]
        for r in fails:
            lines.append(f"- **{r.id}** (run {r.run}): " + "; ".join(r.failures))
    return "\n".join(lines) + "\n"


async def main_async(args: argparse.Namespace) -> int:
    cases = load_cases()
    if args.set:
        cases = [c for c in cases if c.set.value in args.set.split(",")]
    if args.case:
        cases = [c for c in cases if c.id in args.case.split(",")]
    if not cases:
        print("no cases match")
        return 1
    llm = ChatLLM(get_settings(), LLMProvider(args.provider) if args.provider else None)
    out = RUNS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{llm.provider.value}"
    out.mkdir(parents=True, exist_ok=True)
    print(f"{len(cases)} cases x {args.runs} run(s) on {llm.label}")
    results: list[CaseResult] = []
    translator = translator_for(get_settings())  # preview-language cases only
    async with local_bank() as bank:
        for run in range(1, args.runs + 1):
            for case in cases:
                r = await run_case(case, bank, llm, run, args.verbose, translator)
                results.append(r)
                mark = "PASS" if r.passed else "FAIL"
                print(f"  {mark} {case.id} ({r.seconds:.1f}s)"
                      + ("" if r.passed else f"  -> {'; '.join(r.failures)}"))  # fmt: skip
                with (out / "results.jsonl").open("a", encoding="utf-8") as f:
                    f.write(json.dumps(asdict(r), ensure_ascii=False) + "\n")
    await translator.close()
    await asyncio.to_thread(restore, DEMO)
    summary = summarise(results, llm.label)
    (out / "summary.md").write_text(summary, encoding="utf-8")
    print("\n" + summary)
    print(f"Saved to {out}")
    return 0 if all(r.passed for r in results) else 2


def main() -> None:
    # Line by line even when redirected to a file, so progress is visible during long runs.
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    logging.disable(logging.WARNING)
    p = argparse.ArgumentParser(prog="aus-eval", description="Text-mode evals")
    p.add_argument("--provider", choices=[x.value for x in LLMProvider])
    p.add_argument("--set", help="comma-separated case sets")
    p.add_argument("--case", help="comma-separated case ids")
    p.add_argument("--runs", type=int, default=1)
    p.add_argument("-v", "--verbose", action="store_true")
    raise SystemExit(asyncio.run(main_async(p.parse_args())))


if __name__ == "__main__":
    main()
