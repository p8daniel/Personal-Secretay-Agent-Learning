"""Run agenda / mail eval suites: dataset → model → code graders → score report."""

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

from evals.graders import grade_agenda_case, grade_mail_case  # noqa: E402
from secretary.agenda import AgendaValidationError, extract_json_object  # noqa: E402
from secretary.client import LLMError, complete  # noqa: E402
from secretary.config import load_settings  # noqa: E402
from secretary.loop import summarize_mailbox  # noqa: E402
from secretary.mail_summary import MailValidationError, generate_mail_summary  # noqa: E402
from secretary.prompts import build_agenda_messages  # noqa: E402

EVALS_DIR = Path(__file__).resolve().parent
DATASET_AGENDA = EVALS_DIR / "dataset.json"
DATASET_MAIL = EVALS_DIR / "dataset_mail.json"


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
        except AgendaValidationError as exc:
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
            # Hit real tools so forbid_write_tools can inspect tool_trace.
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
    except (MailValidationError, AgendaValidationError) as exc:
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


def run_eval(
    *,
    suite: str = "agenda",
    dataset_path: Path | None = None,
    case_id: str | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    settings = load_settings()
    if dataset_path is None:
        dataset_path = DATASET_MAIL if suite == "mail" else DATASET_AGENDA
    dataset = load_dataset(dataset_path)
    capability = str(dataset.get("capability") or suite)
    cases = list(dataset.get("cases") or [])
    if case_id:
        cases = [c for c in cases if c["id"] == case_id]
        if not cases:
            raise SystemExit(f"case not found: {case_id}")
    if limit is not None:
        cases = cases[:limit]

    runner = run_mail_case if capability == "mail" else run_agenda_case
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
        choices=("agenda", "mail"),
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
        # Missing API key, etc. — message must not include secrets.
        print(f"config error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_human(report)

    # Non-zero if average below a soft gate (still useful in CI later).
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
