"""Unit tests for mock calendar/task tools (no LLM)."""

from __future__ import annotations

import json

from secretary.tools import execute_tool, list_events, list_tasks, tool_schemas
from secretary.tools.calendar import LIST_EVENTS_DESCRIPTION
from secretary.tools.store import clear_store_cache
from secretary.tools.tasks import LIST_TASKS_DESCRIPTION


def setup_function() -> None:
    clear_store_cache()


def test_list_events_filters_by_date():
    result = list_events("2026-11-25")
    assert result["ok"] is True
    assert result["count"] == 5
    ids = {e["id"] for e in result["events"]}
    assert "evt_standup" in ids
    assert "evt_overlap_a" in ids
    assert "evt_other_day" not in ids
    # Verbose production-shaped fields present
    sample = result["events"][0]
    assert "attendees" in sample
    assert "html_link" in sample
    assert "raw_notes" in sample
    assert "meta" in result


def test_list_events_empty_day():
    result = list_events("2026-12-31")
    assert result["ok"] is True
    assert result["count"] == 0
    assert result["events"] == []


def test_list_events_rejects_bad_date():
    result = execute_tool("list_events", {"date": "25-11-2026"})
    assert result["ok"] is False
    assert "YYYY-MM-DD" in result["error"]


def test_list_tasks_default_open():
    result = list_tasks()
    assert result["ok"] is True
    assert result["count"] == 3
    assert all(t["status"] == "open" for t in result["tasks"])
    sample = result["tasks"][0]
    assert "raw_payload" in sample
    assert "checklist" in sample


def test_list_tasks_all_includes_done():
    result = list_tasks("all")
    assert result["count"] == 4
    assert any(t["status"] == "done" for t in result["tasks"])


def test_schemas_have_exclusion_language():
    assert "Do not use this for to-dos" in LIST_EVENTS_DESCRIPTION
    assert "Do not use this for calendar meetings" in LIST_TASKS_DESCRIPTION
    schemas = tool_schemas()
    names = {s["function"]["name"] for s in schemas}
    assert names == {"list_events", "list_tasks"}
    for schema in schemas:
        desc = schema["function"]["description"]
        assert "Do not use" in desc
        assert len(desc.split(".")) >= 3


def test_execute_tool_list_tasks_json_args():
    result = execute_tool("list_tasks", json.dumps({"status": "done"}))
    assert result["ok"] is True
    assert result["count"] == 1
    assert result["tasks"][0]["id"] == "tsk_done"


def test_execute_write_tool_blocked_without_hitl():
    result = execute_tool("send_email", {})
    assert result["ok"] is False
    assert "HITL" in result["error"] or "approval" in result["error"]


def test_execute_truly_unknown_tool():
    result = execute_tool("fly_to_moon", {})
    assert result["ok"] is False
    assert "unknown tool" in result["error"]
