"""Workflow loop unit tests (tools only — no LLM)."""

from __future__ import annotations

from secretary.context_budget import slim_event, slim_task
from secretary.tools.calendar import list_events
from secretary.tools.store import clear_store_cache
from secretary.tools.tasks import list_tasks


def setup_function() -> None:
    clear_store_cache()


def test_tool_results_can_build_day_context_shape():
    events = list_events("2026-11-25")
    tasks = list_tasks("open")
    day = {
        "date": "2026-11-25",
        "timezone": "Europe/Paris",
        "events": [slim_event(e) for e in events["events"]],
        "tasks": [slim_task(t) for t in tasks["tasks"]],
    }
    assert len(day["events"]) == 5
    assert len(day["tasks"]) == 3
    assert {"id", "start", "end", "title"} <= set(day["events"][0])
    assert "attendees" not in day["events"][0]
    assert "provider_blob" not in day["events"][0]
    assert "raw_payload" not in day["tasks"][0]


def test_workflow_requires_settings_for_llm(monkeypatch):
    """Sanity: workflow calls generate_agenda; we only verify tool stage here."""
    events = list_events("2026-11-25")
    assert events["ok"] is True
    # Ensure overlap fixtures are present for later LLM conflict checks.
    ids = {e["id"] for e in events["events"]}
    assert {"evt_overlap_a", "evt_overlap_b"} <= ids
