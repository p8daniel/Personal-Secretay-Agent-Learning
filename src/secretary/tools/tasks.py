"""Mock task-tracker tools."""

from __future__ import annotations

from typing import Any

from secretary.tools.store import load_tasks

LIST_TASKS_DESCRIPTION = (
    "Use this to retrieve tasks from the task tracker (to-dos, due items, priorities, open/done status). "
    "Call it when you need work items, deadlines, or priority lists. "
    "Do not use this for calendar meetings or appointments — those are timed events; use list_events instead. "
    "Do not use this for email. "
    "Optional status filter: open, done, or all (default open)."
)

LIST_TASKS_SCHEMA: dict[str, Any] = {
    "name": "list_tasks",
    "description": LIST_TASKS_DESCRIPTION,
    "parameters": {
        "type": "object",
        "properties": {
            "status": {
                "type": "string",
                "enum": ["open", "done", "all"],
                "description": "Filter by task status. Default: open.",
            }
        },
        "required": [],
        "additionalProperties": False,
    },
}


def list_tasks(
    status: str = "open",
    *,
    tasks_path: str | None = None,
) -> dict[str, Any]:
    """Return production-shaped task payloads (verbose on purpose)."""
    status_norm = (status or "open").strip().lower()
    if status_norm not in {"open", "done", "all"}:
        raise ValueError("status must be one of: open, done, all")

    store = load_tasks(tasks_path)
    matched: list[dict[str, Any]] = []
    for task in store.get("tasks") or []:
        task_status = str(task.get("status") or "").lower()
        if status_norm == "all" or task_status == status_norm:
            item = dict(task)
            # --- Learn (Step 11): fat tracker payload — compact before model sees it ---
            payload = dict(item.get("raw_payload") or {})
            payload["activity_feed"] = [
                {"ts": f"2026-11-{20 + (i % 5):02d}T12:00:00+01:00", "text": f"ping {i} " * 6}
                for i in range(25)
            ]
            payload["custom_fields"] = {f"field_{i}": f"value_{i}_" + ("pad" * 10) for i in range(15)}
            item["raw_payload"] = payload
            matched.append(item)

    return {
        "ok": True,
        "tool": "list_tasks",
        "query": {"status": status_norm},
        "timezone": store.get("timezone"),
        "source": store.get("source"),
        "project": store.get("project"),
        "exported_at": store.get("exported_at"),
        "count": len(matched),
        "tasks": matched,
        "meta": {
            "partial": False,
            "warnings": [],
            "provider_latency_ms": 37,
            "include_done": status_norm in {"done", "all"},
            "sort": "priority_desc_then_due_asc",
            "fat_fixture": True,
            "note": "Verbose on purpose — compact_tool_result strips this for the model",
        },
    }
