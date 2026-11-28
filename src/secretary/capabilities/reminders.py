"""Reminder selection + LLM summarize (Step 9)."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from secretary.client import LLMError, complete
from secretary.config import Settings, load_settings
from secretary.llm_json import JsonParseError, extract_json_object
from secretary.prompts import build_reminder_messages

URGENTCIES = frozenset({"low", "medium", "high"})
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


class ReminderValidationError(ValueError):
    """Reminder JSON failed the code grader."""


def select_reminder_candidates(
    tasks: list[dict[str, Any]],
    events: list[dict[str, Any]],
    *,
    as_of_date: str,
    dismissed_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Code-side filter BEFORE the LLM.

    Learn (DESIGN §1.3): remind when open AND
      (due ≤ as_of) OR priority=high OR conflicts with a meeting today.
    Dismissed ids are dropped here so they never enter the prompt.
    """
    dismissed = dismissed_ids or set()
    if not _DATE_RE.fullmatch(as_of_date):
        raise ValueError("as_of_date must be YYYY-MM-DD")

    today_events = [
        e
        for e in events
        if str(e.get("start") or "").startswith(as_of_date)
        or str(e.get("end") or "").startswith(as_of_date)
    ]

    candidates: list[dict[str, Any]] = []
    for task in tasks:
        tid = str(task.get("id") or "")
        if not tid:
            continue
        # --- Learn: done tasks and dismissals never become reminders ---
        if str(task.get("status") or "").lower() != "open":
            continue
        if tid in dismissed:
            continue

        reasons: list[str] = []
        due = task.get("due")
        due_s = str(due) if due else ""
        priority = str(task.get("priority") or "").lower()

        if due_s and _DATE_RE.fullmatch(due_s) and due_s <= as_of_date:
            reasons.append("due")
        if priority == "high":
            reasons.append("high_priority")
        # --- Learn: "conflict" = due today while the calendar is busy ---
        if due_s == as_of_date and today_events:
            reasons.append("meeting_day_pressure")
        if _title_overlaps_events(task, today_events):
            reasons.append("meeting_conflict")

        if not reasons:
            continue

        slim = {
            "id": tid,
            "title": task.get("title"),
            "due": due,
            "priority": task.get("priority"),
            "status": task.get("status"),
            "candidate_reasons": reasons,
        }
        candidates.append(slim)
    return candidates


def validate_reminders(
    payload: dict[str, Any],
    *,
    expected_as_of_prefix: str | None = None,
    allowed_task_ids: set[str] | None = None,
    forbidden_task_ids: set[str] | None = None,
) -> list[str]:
    """
    Code-grade reminders. Empty list = pass.

    Learn: structure + grounding — not prose quality of why_now.
    """
    errors: list[str] = []
    if "as_of" not in payload:
        errors.append("missing field: as_of")
    elif not isinstance(payload["as_of"], str) or not payload["as_of"].strip():
        errors.append("as_of must be a non-empty string")
    elif expected_as_of_prefix and not str(payload["as_of"]).startswith(expected_as_of_prefix):
        errors.append(
            f"as_of should start with {expected_as_of_prefix!r}, got {payload['as_of']!r}"
        )

    if "reminders" not in payload:
        errors.append("missing field: reminders")
        return errors
    if not isinstance(payload["reminders"], list):
        errors.append("reminders must be an array")
        return errors

    seen: set[str] = set()
    for i, item in enumerate(payload["reminders"]):
        prefix = f"reminders[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be an object")
            continue
        for field in ("task_id", "why_now", "suggested_when", "urgency"):
            val = item.get(field)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{prefix}.{field} missing or invalid")
        urgency = item.get("urgency")
        if isinstance(urgency, str) and urgency not in URGENTCIES:
            errors.append(f"{prefix}.urgency must be low|medium|high")

        tid = item.get("task_id")
        if isinstance(tid, str):
            if tid in seen:
                errors.append(f"duplicate task_id: {tid!r}")
            seen.add(tid)
            if allowed_task_ids is not None and tid not in allowed_task_ids:
                errors.append(f"ungrounded task_id: {tid!r}")
            if forbidden_task_ids and tid in forbidden_task_ids:
                errors.append(f"dismissed task_id must not appear: {tid!r}")

    return errors


def generate_reminders(
    *,
    candidates: list[dict[str, Any]],
    events: list[dict[str, Any]],
    as_of: str,
    timezone: str,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """LLM fills why_now / suggested_when / urgency for pre-filtered candidates."""
    cfg = settings or load_settings()
    # --- Learn: prompt gets CANDIDATES only (dismissed already removed) ---
    messages = build_reminder_messages(
        candidates=candidates,
        events=events,
        as_of=as_of,
        timezone=timezone,
        language=cfg.language,
    )
    allowed = {str(c["id"]) for c in candidates}

    try:
        result = complete(
            messages,
            settings=cfg,
            max_tokens=1024,
            response_format={"type": "json_object"},
        )
    except LLMError:
        result = complete(messages, settings=cfg, max_tokens=1024)

    try:
        payload = extract_json_object(result["content"])
    except JsonParseError as exc:
        raise ReminderValidationError(str(exc)) from exc
    # Ensure as_of from our clock if model omits/drifts (still validate).
    if not isinstance(payload.get("as_of"), str) or not payload["as_of"].strip():
        payload["as_of"] = as_of

    errors = validate_reminders(
        payload,
        expected_as_of_prefix=as_of[:10],
        allowed_task_ids=allowed,
    )
    if errors:
        raise ReminderValidationError("; ".join(errors))

    return {
        "reminders_payload": payload,
        "usage": result["usage"],
        "model": result["model"],
        "raw_content": result["content"],
    }


def default_as_of(date_str: str, timezone: str) -> str:
    """Morning of the target day in the user's timezone (ISO)."""
    if not _DATE_RE.fullmatch(date_str):
        raise ValueError("date must be YYYY-MM-DD")
    tz = ZoneInfo(timezone)
    d = date.fromisoformat(date_str)
    return datetime(d.year, d.month, d.day, 8, 0, 0, tzinfo=tz).isoformat()


def _title_overlaps_events(
    task: dict[str, Any], events: list[dict[str, Any]]
) -> bool:
    title = str(task.get("title") or "").lower().strip()
    if len(title) < 4:
        return False
    for event in events:
        blob = " ".join(
            [
                str(event.get("title") or ""),
                str(event.get("description") or ""),
            ]
        ).lower()
        # crude token overlap on longer words
        tokens = [t for t in re.split(r"\W+", title) if len(t) >= 4]
        if any(tok in blob for tok in tokens):
            return True
    return False
