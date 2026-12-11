"""`uv run aus-mockdata generate` and `uv run aus-mockdata load`. Phase 2."""

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="aus-mockdata", description="SIMULATED data tools")
    parser.add_argument("command", choices=["generate", "load", "kb"])
    args = parser.parse_args()
    raise SystemExit(f"'{args.command}' is built in Phase 2")


if __name__ == "__main__":
    main()
