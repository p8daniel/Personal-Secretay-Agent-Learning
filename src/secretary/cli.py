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
from secretary.config import load_settings
from secretary.loop import (
    LoopError,
    generate_agenda_for_date,
    generate_reminders_for_date,
    summarize_mailbox,
)
from secretary.mail_summary import MailValidationError
from secretary.memory import (
    clear_dismissals,
    dismiss_task,
    dismissed_task_ids,
    load_memory,
    undismiss_task,
)
from secretary.reminders import ReminderValidationError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="secretary", description="Personal secretary CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    agenda_parser = sub.add_parser(
        "agenda",
        help="Build a structured daily agenda (fixture, workflow tools, or agent loop)",
    )
    agenda_parser.add_argument(
        "--fixture",
        type=Path,
        help="Legacy Step-4 path: day context JSON injected into the prompt",
    )
    agenda_parser.add_argument(
        "--date",
        help="ISO date YYYY-MM-DD — loads data via tools (default mode: workflow)",
    )
    agenda_parser.add_argument(
        "--mode",
        choices=("workflow", "agent"),
        default="workflow",
        help="workflow=fixed tool calls; agent=model chooses tools (default: workflow)",
    )
    agenda_parser.add_argument(
        "--raw",
        action="store_true",
        help="Also print raw model content on stderr",
    )

    mail_parser = sub.add_parser(
        "mail",
        help="Summarize inbox emails (untrusted bodies; read-only tools)",
    )
    mail_parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Max recent emails to list/summarize (default: 10)",
    )
    mail_parser.add_argument(
        "--id",
        action="append",
        dest="email_ids",
        help="Summarize only these email id(s); repeatable",
    )
    mail_parser.add_argument(
        "--mode",
        choices=("workflow", "agent"),
        default="workflow",
        help="workflow=fixed fetch then summarize; agent=model chooses mail tools",
    )
    mail_parser.add_argument(
        "--raw",
        action="store_true",
        help="Also print raw model content on stderr",
    )

    remind_parser = sub.add_parser(
        "remind",
        help="Remind about due/high-priority tasks (respects dismissed memory)",
    )
    remind_parser.add_argument(
        "--date",
        default="2026-11-25",
        help="ISO date YYYY-MM-DD (default: fixture busy day 2026-11-25)",
    )
    remind_parser.add_argument(
        "--dismiss",
        metavar="TASK_ID",
        help="Persist dismissal for TASK_ID (no LLM) and exit",
    )
    remind_parser.add_argument(
        "--undismiss",
        metavar="TASK_ID",
        help="Remove TASK_ID from dismissals (no LLM) and exit",
    )
    remind_parser.add_argument(
        "--list-dismissed",
        action="store_true",
        help="Print dismissed task ids from data/memory.json and exit",
    )
    remind_parser.add_argument(
        "--clear-dismissed",
        action="store_true",
        help="Clear all dismissals and exit",
    )
    remind_parser.add_argument(
        "--memory",
        type=Path,
        help="Override path to memory JSON (default: data/memory.json)",
    )
    remind_parser.add_argument(
        "--raw",
        action="store_true",
        help="Also print raw model content on stderr",
    )

    args = parser.parse_args(argv)

    if args.command == "agenda":
        return _cmd_agenda(
            fixture=args.fixture,
            date=args.date,
            mode=args.mode,
            raw=args.raw,
        )
    if args.command == "mail":
        return _cmd_mail(
            limit=args.limit,
            email_ids=args.email_ids,
            mode=args.mode,
            raw=args.raw,
        )
    if args.command == "remind":
        return _cmd_remind(
            date=args.date,
            dismiss=args.dismiss,
            undismiss=args.undismiss,
            list_dismissed=args.list_dismissed,
            clear_dismissed=args.clear_dismissed,
            memory=args.memory,
            raw=args.raw,
        )

    parser.error(f"unknown command: {args.command}")
    return 2


def _cmd_agenda(
    *,
    fixture: Path | None,
    date: str | None,
    mode: str,
    raw: bool,
) -> int:
    if fixture and date:
        print("use either --fixture or --date, not both", file=sys.stderr)
        return 1

    if not fixture and not date:
        # Default: tool workflow for the busy fixture day.
        date = "2026-11-25"

    try:
        if fixture:
            day_context = load_day_context(fixture)
            print(f"fixture={fixture}", file=sys.stderr)
            print(
                f"date={day_context['date']} tz={day_context['timezone']} mode=direct",
                file=sys.stderr,
            )
            result = generate_agenda(day_context)
        else:
            settings = load_settings()
            assert date is not None
            print(f"date={date} tz={settings.timezone} mode={mode}", file=sys.stderr)
            result = generate_agenda_for_date(date, mode=mode, settings=settings)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 1
    except LLMError as exc:
        print(f"llm error: {exc}", file=sys.stderr)
        return 2
    except AgendaValidationError as exc:
        print(f"validation error: {exc}", file=sys.stderr)
        return 3
    except LoopError as exc:
        print(f"loop error: {exc}", file=sys.stderr)
        return 4

    if raw:
        print(result.get("raw_content", ""), file=sys.stderr)

    print(json.dumps(result["agenda"], ensure_ascii=False, indent=2))
    print("---", file=sys.stderr)
    print(f"model={result['model']} usage={result['usage']}", file=sys.stderr)
    if result.get("tool_trace"):
        print(f"tool_trace={json.dumps(result['tool_trace'], ensure_ascii=False)}", file=sys.stderr)
    if result.get("iterations") is not None:
        print(f"iterations={result['iterations']}", file=sys.stderr)
    print("ok: agenda JSON validated", file=sys.stderr)
    return 0


def _cmd_mail(
    *,
    limit: int,
    email_ids: list[str] | None,
    mode: str,
    raw: bool,
) -> int:
    try:
        settings = load_settings()
        print(
            f"mail limit={limit} ids={email_ids or 'all-listed'} mode={mode}",
            file=sys.stderr,
        )
        result = summarize_mailbox(
            limit=limit,
            email_ids=email_ids,
            mode=mode,
            settings=settings,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 1
    except LLMError as exc:
        print(f"llm error: {exc}", file=sys.stderr)
        return 2
    except MailValidationError as exc:
        print(f"validation error: {exc}", file=sys.stderr)
        return 3
    except LoopError as exc:
        print(f"loop error: {exc}", file=sys.stderr)
        return 4

    if raw:
        print(result.get("raw_content", ""), file=sys.stderr)

    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
    print("---", file=sys.stderr)
    print(f"model={result['model']} usage={result['usage']}", file=sys.stderr)
    if result.get("tool_trace"):
        print(f"tool_trace={json.dumps(result['tool_trace'], ensure_ascii=False)}", file=sys.stderr)
    if result.get("iterations") is not None:
        print(f"iterations={result['iterations']}", file=sys.stderr)
    print("ok: mail summary JSON validated", file=sys.stderr)
    return 0


def _cmd_remind(
    *,
    date: str,
    dismiss: str | None,
    undismiss: str | None,
    list_dismissed: bool,
    clear_dismissed: bool,
    memory: Path | None,
    raw: bool,
) -> int:
    try:
        # --- Learn: memory mutations need no LLM — just the small JSON file ---
        if list_dismissed:
            mem = load_memory(memory)
            print(json.dumps(mem, ensure_ascii=False, indent=2))
            return 0
        if clear_dismissed:
            print(json.dumps(clear_dismissals(path=memory), ensure_ascii=False, indent=2))
            print("ok: dismissals cleared", file=sys.stderr)
            return 0
        if dismiss:
            print(json.dumps(dismiss_task(dismiss, path=memory), ensure_ascii=False, indent=2))
            print(f"ok: dismissed {dismiss}", file=sys.stderr)
            return 0
        if undismiss:
            print(json.dumps(undismiss_task(undismiss, path=memory), ensure_ascii=False, indent=2))
            print(f"ok: undismissed {undismiss}", file=sys.stderr)
            return 0

        settings = load_settings()
        print(
            f"remind date={date} tz={settings.timezone} "
            f"dismissed={sorted(dismissed_task_ids(memory))}",
            file=sys.stderr,
        )
        result = generate_reminders_for_date(
            date,
            settings=settings,
            memory_path=memory,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 1
    except LLMError as exc:
        print(f"llm error: {exc}", file=sys.stderr)
        return 2
    except ReminderValidationError as exc:
        print(f"validation error: {exc}", file=sys.stderr)
        return 3
    except LoopError as exc:
        print(f"loop error: {exc}", file=sys.stderr)
        return 4

    if raw:
        print(result.get("raw_content", ""), file=sys.stderr)

    print(json.dumps(result["reminders_payload"], ensure_ascii=False, indent=2))
    print("---", file=sys.stderr)
    print(f"model={result['model']} usage={result['usage']}", file=sys.stderr)
    if result.get("tool_trace"):
        print(f"tool_trace={json.dumps(result['tool_trace'], ensure_ascii=False)}", file=sys.stderr)
    print("ok: reminders JSON validated", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
