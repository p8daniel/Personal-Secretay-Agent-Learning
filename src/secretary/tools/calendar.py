"""Mock calendar tools (read)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from secretary.tools.mutations import load_mutations, merge_calendar_events
from secretary.tools.store import load_calendar

LIST_EVENTS_DESCRIPTION = (
    "Use this to retrieve calendar events for a specific calendar day "
    "(meetings, appointments, and other timed calendar entries). "
    "Call it when you need the user's schedule or to detect meeting conflicts. "
    "Do not use this for to-dos, reminders, or task tracker items — those are not calendar events; "
    "use list_tasks instead. "
    "Do not use this for email. "
    "Pass date as YYYY-MM-DD in the user's timezone context."
)

LIST_EVENTS_SCHEMA: dict[str, Any] = {
    "name": "list_events",
    "description": LIST_EVENTS_DESCRIPTION,
    "parameters": {
        "type": "object",
        "properties": {
            "date": {
                "type": "string",
                "description": "Calendar day to list, ISO format YYYY-MM-DD.",
            }
        },
        "required": ["date"],
        "additionalProperties": False,
    },
}


def list_events(
    date_str: str,
    *,
    calendar_path: str | None = None,
    mutations_path: str | None = None,
) -> dict[str, Any]:
    """Return production-shaped event payloads for one day (verbose on purpose)."""
    day = _parse_date(date_str)
    store = load_calendar(calendar_path)
    # --- Learn: reads see fixture + HITL-approved mutation overlay ---
    mut = load_mutations(mutations_path)
    all_events = merge_calendar_events(list(store.get("events") or []), mut)
    matched = [dict(e) for e in all_events if _event_on_day(str(e.get("start") or ""), day)]
    # --- Learn (Step 11): inflate production-shaped noise 3–5× ---
    # Compact in context_budget before re-injecting into the agent loop.
    for event in matched:
        notes = str(event.get("raw_notes") or "")
        event["raw_notes"] = (notes + " | sync-meta ") * 8
        event["provider_blob"] = {
            "etag": f"fat-{event.get('id')}",
            "sync_token": "x" * 200,
            "attachments_meta": [
                {"name": f"doc_{i}.pdf", "bytes": 10000 + i, "mime": "application/pdf"}
                for i in range(12)
            ],
            "changelog": [f"noop revision {i} on {day.isoformat()}" for i in range(20)],
        }

    return {
        "ok": True,
        "tool": "list_events",
        "query": {"date": day.isoformat()},
        "timezone": store.get("timezone"),
        "source": store.get("source"),
        "exported_at": store.get("exported_at"),
        "count": len(matched),
        "events": matched,
        "meta": {
            "partial": False,
            "warnings": [],
            "provider_latency_ms": 42,
            "page": 1,
            "page_size": 100,
            "next_page_token": None,
            "mutations_applied": True,
            "fat_fixture": True,
            "note": "Verbose on purpose — compact_tool_result strips this for the model",
        },
    }


def _parse_date(date_str: str) -> date:
    try:
        return date.fromisoformat(date_str)
    except ValueError as exc:
        raise ValueError(f"date must be YYYY-MM-DD, got {date_str!r}") from exc


def _event_on_day(start_iso: str, day: date) -> bool:
    if not start_iso:
        return False
    try:
        dt = datetime.fromisoformat(start_iso)
        return dt.date() == day
    except ValueError:
        return start_iso.startswith(day.isoformat())
