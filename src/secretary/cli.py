"""CLI entrypoints for the personal secretary."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from secretary.agenda import (
    AgendaValidationError,
    generate_agenda,
    load_day_context,
)
from secretary.client import LLMError
from secretary.config import project_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="secretary", description="Personal secretary CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    agenda_parser = sub.add_parser("agenda", help="Build a structured daily agenda from a fixture")
    agenda_parser.add_argument(
        "--fixture",
        type=Path,
        default=project_root() / "fixtures" / "day_context.json",
        help="Path to day context JSON (default: fixtures/day_context.json)",
    )
    agenda_parser.add_argument(
        "--raw",
        action="store_true",
        help="Also print raw model content on stderr",
    )

    args = parser.parse_args(argv)

    if args.command == "agenda":
        return _cmd_agenda(args.fixture, raw=args.raw)

    parser.error(f"unknown command: {args.command}")
    return 2


def _cmd_agenda(fixture: Path, *, raw: bool) -> int:
    try:
        day_context = load_day_context(fixture)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"fixture error: {exc}", file=sys.stderr)
        return 1

    print(f"fixture={fixture}", file=sys.stderr)
    print(f"date={day_context['date']} tz={day_context['timezone']}", file=sys.stderr)

    try:
        result = generate_agenda(day_context)
    except LLMError as exc:
        print(f"llm error: {exc}", file=sys.stderr)
        return 2
    except AgendaValidationError as exc:
        print(f"validation error: {exc}", file=sys.stderr)
        return 3

    if raw:
        print(result["raw_content"], file=sys.stderr)

    print(json.dumps(result["agenda"], ensure_ascii=False, indent=2))
    print("---", file=sys.stderr)
    print(f"model={result['model']} usage={result['usage']}", file=sys.stderr)
    print("ok: agenda JSON validated", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
