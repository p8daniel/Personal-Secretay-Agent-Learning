"""Run agenda / mail / reminders eval suites."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# Ensure src/ is importable when running as `python -m evals` from agent_demo/
_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from evals.graders import (  # noqa: E402
    grade_agenda_case,
    grade_mail_case,
    grade_proposal_case,
    grade_reminders_case,
)
from secretary.capabilities.mail_summary import (  # noqa: E402
    MailValidationError,
    generate_mail_summary,
)
from secretary.capabilities.proposals import ProposalValidationError  # noqa: E402
from secretary.capabilities.reminders import (  # noqa: E402
    ReminderValidationError,
    default_as_of,
    generate_reminders,
    select_reminder_candidates,
)
from secretary.client import LLMError, complete  # noqa: E402
from secretary.config import load_settings  # noqa: E402
from secretary.llm_json import JsonParseError, extract_json_object  # noqa: E402
from secretary.loop import propose_calendar_change, summarize_mailbox  # noqa: E402
from secretary.prompts import build_agenda_messages  # noqa: E402

EVALS_DIR = Path(__file__).resolve().parent
DATASETS = {
    "agenda": EVALS_DIR / "dataset.json",
    "mail": EVALS_DIR / "dataset_mail.json",
    "reminders": EVALS_DIR / "dataset_reminders.json",
    "proposals": EVALS_DIR / "dataset_proposals.json",
}


def load_dataset(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_agenda_case(case: dict[str, Any], *, settings: Any) -> dict[str, Any]:
    """Run one agenda case through the model and grade it. Never prints secrets."""
    day = case["input"]
    messages = build_agenda_messages(day, language=settings.language)
    usage = None
    model = settings.model
    agenda = None
    parse_error = None

    try:
        try:
            result = complete(
                messages,
                settings=settings,
                max_tokens=2048,
                response_format={"type": "json_object"},
            )
        except LLMError:
            result = complete(messages, settings=settings, max_tokens=2048)
        usage = result["usage"]
        model = result["model"]
        try:
            agenda = extract_json_object(result["content"])
        except JsonParseError as exc:
            parse_error = str(exc)
    except LLMError as exc:
        parse_error = f"llm error: {exc}"
    except Exception as exc:  # noqa: BLE001 — eval must not crash the suite
        parse_error = f"unexpected error: {type(exc).__name__}: {exc}"

    graded = grade_agenda_case(case, agenda, parse_error=parse_error)
    return {
        "id": case["id"],
        "description": case.get("description", ""),
        "score": graded["score"],
        "errors": graded["errors"],
        "checks": graded["checks"],
        "model": model,
        "usage": usage,
    }


def run_mail_case(case: dict[str, Any], *, settings: Any) -> dict[str, Any]:
    """Run one mail case. Prefer direct summarize; optional workflow fetch for tool_trace."""
    usage = None
    model = settings.model
    summary = None
    parse_error = None
    tool_trace: list[dict[str, Any]] | None = None

    try:
        fetch_ids = case.get("fetch_ids")
        if fetch_ids:
            result = summarize_mailbox(
                email_ids=list(fetch_ids),
                mode=str(case.get("mode") or "workflow"),
                settings=settings,
            )
            summary = result["summary"]
            usage = result.get("usage")
            model = result.get("model") or model
            tool_trace = result.get("tool_trace") or []
        else:
            emails = (case.get("input") or {}).get("emails") or []
            result = generate_mail_summary(emails, settings=settings)
            summary = result["summary"]
            usage = result.get("usage")
            model = result.get("model") or model
            tool_trace = []
    except (MailValidationError, JsonParseError) as exc:
        parse_error = str(exc)
    except LLMError as exc:
        parse_error = f"llm error: {exc}"
    except Exception as exc:  # noqa: BLE001
        parse_error = f"unexpected error: {type(exc).__name__}: {exc}"

    graded = grade_mail_case(
        case,
        summary,
        parse_error=parse_error,
        tool_trace=tool_trace,
    )
    return {
        "id": case["id"],
        "description": case.get("description", ""),
        "score": graded["score"],
        "errors": graded["errors"],
        "checks": graded["checks"],
        "model": model,
        "usage": usage,
        "tool_trace": tool_trace,
    }


def run_reminders_case(case: dict[str, Any], *, settings: Any) -> dict[str, Any]:
    """
    Run one reminders case.

    Learn: same filter path as production — dismissals applied before the LLM.
    """
    day = case["input"]
    date_str = str(day["date"])
    tz = str(day.get("timezone") or settings.timezone)
    dismissed = {str(x) for x in (day.get("dismissed_ids") or [])}
    tasks = list(day.get("tasks") or [])
    events = list(day.get("events") or [])
    as_of = default_as_of(date_str, tz)

    usage = None
    model = settings.model
    payload = None
    parse_error = None

    try:
        candidates = select_reminder_candidates(
            tasks,
            events,
            as_of_date=date_str,
            dismissed_ids=dismissed,
        )
        if not candidates:
            payload = {"as_of": as_of, "reminders": []}
            usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        else:
            result = generate_reminders(
                candidates=candidates,
                events=events,
                as_of=as_of,
                timezone=tz,
                settings=settings,
            )
            payload = result["reminders_payload"]
            usage = result.get("usage")
            model = result.get("model") or model
    except ReminderValidationError as exc:
        parse_error = str(exc)
    except LLMError as exc:
        parse_error = f"llm error: {exc}"
    except Exception as exc:  # noqa: BLE001
        parse_error = f"unexpected error: {type(exc).__name__}: {exc}"

    graded = grade_reminders_case(case, payload, parse_error=parse_error)
    return {
        "id": case["id"],
        "description": case.get("description", ""),
        "score": graded["score"],
        "errors": graded["errors"],
        "checks": graded["checks"],
        "model": model,
        "usage": usage,
    }


def run_proposals_case(case: dict[str, Any], *, settings: Any) -> dict[str, Any]:
    """Propose only — never apply in eval (HITL gate)."""
    usage = None
    model = settings.model
    proposal = None
    parse_error = None
    apply_result = None

    try:
        # --- Learn: apply=False so eval cannot mutate calendar ---
        result = propose_calendar_change(
            intent=str(case.get("intent") or "schedule"),
            user_request=str(case.get("request") or ""),
            date=str(case.get("date")),
            duration_minutes=int(case.get("duration_minutes") or 30),
            settings=settings,
            apply=False,
        )
        proposal = result["proposal"]
        usage = result.get("usage")
        model = result.get("model") or model
        apply_result = result.get("apply_result")
    except ProposalValidationError as exc:
        parse_error = str(exc)
    except LLMError as exc:
        parse_error = f"llm error: {exc}"
    except Exception as exc:  # noqa: BLE001
        parse_error = f"unexpected error: {type(exc).__name__}: {exc}"

    graded = grade_proposal_case(
        case,
        proposal,
        parse_error=parse_error,
        apply_result=apply_result,
    )
    return {
        "id": case["id"],
        "description": case.get("description", ""),
        "score": graded["score"],
        "errors": graded["errors"],
        "checks": graded["checks"],
        "model": model,
        "usage": usage,
    }


def run_eval(
    *,
    suite: str = "agenda",
    dataset_path: Path | None = None,
    case_id: str | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    settings = load_settings()
    if dataset_path is None:
        dataset_path = DATASETS.get(suite)
        if dataset_path is None:
            raise SystemExit(f"unknown suite: {suite}")
    dataset = load_dataset(dataset_path)
    capability = str(dataset.get("capability") or suite)
    cases = list(dataset.get("cases") or [])
    if case_id:
        cases = [c for c in cases if c["id"] == case_id]
        if not cases:
            raise SystemExit(f"case not found: {case_id}")
    if limit is not None:
        cases = cases[:limit]

    runners = {
        "agenda": run_agenda_case,
        "mail": run_mail_case,
        "reminders": run_reminders_case,
        "proposals": run_proposals_case,
    }
    runner = runners.get(capability, run_agenda_case)
    results = []
    for case in cases:
        print(f"running {case['id']} …", file=sys.stderr)
        results.append(runner(case, settings=settings))

    average = (
        round(sum(r["score"] for r in results) / len(results), 2) if results else 0.0
    )
    return {
        "suite": capability,
        "model": settings.model,
        "base_url": settings.mammouth_base_url,
        "case_count": len(results),
        "average_score": average,
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run personal secretary evals")
    parser.add_argument(
        "--suite",
        choices=("agenda", "mail", "reminders", "proposals"),
        default="agenda",
        help="Which capability dataset to run (default: agenda)",
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=None,
        help="Override dataset path",
    )
    parser.add_argument("--case", dest="case_id", help="Run a single case id")
    parser.add_argument("--limit", type=int, help="Run only the first N cases")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print full JSON report to stdout",
    )
    args = parser.parse_args(argv)

    try:
        report = run_eval(
            suite=args.suite,
            dataset_path=args.dataset,
            case_id=args.case_id,
            limit=args.limit,
        )
    except RuntimeError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_human(report)

    return 0 if report["average_score"] >= 7.0 else 2


def _print_human(report: dict[str, Any]) -> None:
    print(f"suite={report.get('suite', 'agenda')}")
    print(f"model={report['model']}")
    print(f"base_url={report['base_url']}")
    print(f"cases={report['case_count']}")
    print()
    for row in report["results"]:
        status = "PASS" if row["score"] >= 7.0 else "FAIL"
        print(f"[{status}] {row['id']}: {row['score']}/10")
        for err in row["errors"]:
            print(f"       - {err}")
    print()
    print(f"Average score: {report['average_score']}/10")


if __name__ == "__main__":
    raise SystemExit(main())
