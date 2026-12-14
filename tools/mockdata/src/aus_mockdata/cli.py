"""SIMULATED data tools.

uv run aus-mockdata generate   write data/raw/mock_au_core_banking.xlsx
uv run aus-mockdata load       load the workbook into Supabase (replaces bank data)
uv run aus-mockdata baseline   rewrite only the card baseline the console's demo reset uses
uv run aus-mockdata kb         build kb/built/ from kb/source/
uv run aus-mockdata all        all three
"""

import argparse
import asyncio
from dataclasses import asdict

from aus_mockdata import spec


def cmd_generate() -> None:
    from aus_mockdata.bank import generate
    from aus_mockdata.workbook import write_workbook

    ds = generate()
    path = write_workbook(ds)
    print(f"Wrote {path.relative_to(spec.REPO_ROOT)}: "
          f"{len(ds.customers)} customers, {len(ds.transactions)} transactions")  # fmt: skip


def cmd_load() -> None:
    from aus_mockdata.loader import load

    report = asyncio.run(load())
    print("Loaded into Supabase: " + ", ".join(f"{k} {v}" for k, v in asdict(report).items()))


def cmd_baseline() -> None:
    from aus_mockdata.loader import refresh_baseline

    print(f"Card baseline rewritten from the workbook: {asyncio.run(refresh_baseline())} cards")


def cmd_kb() -> None:
    from aus_mockdata.kb import build

    report = build()
    print(report.summary())


def main() -> None:
    parser = argparse.ArgumentParser(prog="aus-mockdata", description="SIMULATED data tools")
    parser.add_argument("command", choices=["generate", "load", "baseline", "kb", "all"])
    args = parser.parse_args()
    if args.command in ("generate", "all"):
        cmd_generate()
    if args.command in ("kb", "all"):
        cmd_kb()
    if args.command in ("load", "all"):
        cmd_load()
    if args.command == "baseline":
        cmd_baseline()


if __name__ == "__main__":
    main()
