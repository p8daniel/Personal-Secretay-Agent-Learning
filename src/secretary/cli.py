"""CLI entrypoints for the personal secretary."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from secretary.capabilities.agenda import (
    AgendaValidationError,
    generate_agenda,
    load_day_context,
)
from secretary.capabilities.mail_summary import MailValidationError
from secretary.capabilities.proposals import ProposalValidationError
from secretary.capabilities.reminders import ReminderValidationError
from secretary.client import LLMError
from secretary.config import load_settings
from secretary.loop import (
    LoopError,
    generate_agenda_for_date,
    generate_reminders_for_date,
    propose_calendar_change,
    summarize_mailbox,
)
from secretary.memory import (
    clear_dismissals,
    dismiss_task,
    dismissed_task_ids,
    load_memory,
    undismiss_task,
)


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
    agenda_parser.add_argument(
        "--stream",
        action="store_true",
        help="Stream agenda tokens to stderr (fixture/direct path); commit only when done",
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

    schedule_parser = sub.add_parser(
        "propose-schedule",
        help="Propose a meeting (JSON only unless --approve / HITL)",
    )
    schedule_parser.add_argument(
        "request",
        help='Natural language request, e.g. "30 min with Alex on 2026-12-01 afternoon"',
    )
    schedule_parser.add_argument(
        "--date",
        default="2026-12-01",
        help="Target day YYYY-MM-DD for free-slot search (default: 2026-12-01)",
    )
    schedule_parser.add_argument(
        "--duration",
        type=int,
        default=30,
        help="Duration minutes for free-slot search (default: 30)",
    )
    _add_hitl_flags(schedule_parser)
    schedule_parser.add_argument("--raw", action="store_true")

    organize_parser = sub.add_parser(
        "organize",
        help="Propose calendar organize plan for a busy day (HITL before writes)",
    )
    organize_parser.add_argument(
        "--date",
        default="2026-11-25",
        help="Day to organize YYYY-MM-DD (default: fixture busy day)",
    )
    organize_parser.add_argument(
        "--request",
        default="Propose small adjustments to reduce overlap / add breathing room.",
        help="Organize instruction for the model",
    )
    _add_hitl_flags(organize_parser)
    organize_parser.add_argument("--raw", action="store_true")

    args = parser.parse_args(argv)

    if args.command == "agenda":
        return _cmd_agenda(
            fixture=args.fixture,
            date=args.date,
            mode=args.mode,
            raw=args.raw,
            stream=args.stream,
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
    if args.command == "propose-schedule":
        return _cmd_propose(
            intent="schedule",
            request=args.request,
            date=args.date,
            duration=args.duration,
            approve=args.approve,
            approve_ids=args.approve_ids,
            interactive=args.interactive,
            raw=args.raw,
        )
    if args.command == "organize":
        return _cmd_propose(
            intent="organize",
            request=args.request,
            date=args.date,
            duration=30,
            approve=args.approve,
            approve_ids=args.approve_ids,
            interactive=args.interactive,
            raw=args.raw,
        )

    parser.error(f"unknown command: {args.command}")
    return 2


def _add_hitl_flags(parser: argparse.ArgumentParser) -> None:
    # --- Learn: no flag ⇒ proposal only; writes never implied ---
    parser.add_argument(
        "--approve",
        action="store_true",
        help="After proposal, apply ALL actions (explicit HITL blanket approve)",
    )
    parser.add_argument(
        "--approve-id",
        action="append",
        dest="approve_ids",
        metavar="ACTION_ID",
        help="Apply only these action_id(s); repeatable",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Ask y/N per action on the terminal before each write",
    )


def _cmd_agenda(
    *,
    fixture: Path | None,
    date: str | None,
    mode: str,
    raw: bool,
    stream: bool = False,
) -> int:
    if fixture and date:
        print("use either --fixture or --date, not both", file=sys.stderr)
        return 1

    # --- Learn: streaming is for the direct prompt path (narrative UX) ---
    # Tool workflow/agent loops stay non-streaming (tool_calls need full messages).
    if stream and date and not fixture:
        print(
            "--stream with --date uses the fixture day_context path instead of tool workflow",
            file=sys.stderr,
        )
        fixture = Path("fixtures/day_context.json")
        date = None
    if stream and not fixture:
        fixture = Path("fixtures/day_context.json")

    if not fixture and not date:
        # Default: tool workflow for the busy fixture day.
        date = "2026-11-25"

    try:
        if fixture:
            day_context = load_day_context(fixture)
            print(f"fixture={fixture}", file=sys.stderr)
            print(
                f"date={day_context['date']} tz={day_context['timezone']} "
                f"mode=direct stream={stream}",
                file=sys.stderr,
            )

            def _on_delta(text: str) -> None:
                # --- Learn: UX only — do not treat this as committed history ---
                print(text, end="", file=sys.stderr, flush=True)

            result = generate_agenda(
                day_context,
                stream=stream,
                on_delta=_on_delta if stream else None,
            )
            if stream:
                print(file=sys.stderr)  # newline after token stream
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


def _cmd_propose(
    *,
    intent: str,
    request: str,
    date: str,
    duration: int,
    approve: bool,
    approve_ids: list[str] | None,
    interactive: bool,
    raw: bool,
) -> int:
    apply = bool(approve or approve_ids or interactive)
    try:
        settings = load_settings()
        print(
            f"{intent} date={date} apply={apply} "
            f"approve_all={approve} approve_ids={approve_ids or []} "
            f"interactive={interactive}",
            file=sys.stderr,
        )
        result = propose_calendar_change(
            intent=intent,
            user_request=request,
            date=date,
            duration_minutes=duration,
            settings=settings,
            approve_all=approve,
            approve_ids=set(approve_ids or []),
            interactive=interactive,
            apply=apply,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 1
    except LLMError as exc:
        print(f"llm error: {exc}", file=sys.stderr)
        return 2
    except ProposalValidationError as exc:
        print(f"validation error: {exc}", file=sys.stderr)
        return 3
    except LoopError as exc:
        print(f"loop error: {exc}", file=sys.stderr)
        return 4

    if raw:
        print(result.get("raw_content", ""), file=sys.stderr)

    out = {
        "proposal": result["proposal"],
        "apply_result": result.get("apply_result"),
        "note": result.get("note"),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print("---", file=sys.stderr)
    print(f"model={result['model']} usage={result['usage']}", file=sys.stderr)
    if result.get("tool_trace"):
        print(f"tool_trace={json.dumps(result['tool_trace'], ensure_ascii=False)}", file=sys.stderr)
    print("ok: proposal JSON validated", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
