"""HITL gate + mock calendar writes (no LLM)."""

from __future__ import annotations

from pathlib import Path

import pytest

from secretary.hitl import confirm_action
from secretary.capabilities.proposals import apply_proposal, validate_proposal
from secretary.tools import execute_tool, find_free_slot, list_events, tool_schemas
from secretary.tools.mutations import clear_mutations
from secretary.tools.registry import WRITE_TOOL_NAMES
from secretary.tools.store import clear_store_cache


@pytest.fixture(autouse=True)
def _isolated_mutations(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # --- Learn: isolate overlay so tests never touch real data/ ---
    path = tmp_path / "calendar_mutations.json"
    monkeypatch.setattr(
        "secretary.tools.mutations.DEFAULT_MUTATIONS_PATH",
        path,
    )
    clear_mutations(path=path)
    clear_store_cache()
    yield path
    clear_store_cache()


def test_write_blocked_without_approved_flag():
    before = list_events("2026-12-01")
    result = execute_tool(
        "create_event",
        {
            "title": "HACKED",
            "start": "2026-12-01T14:00:00+01:00",
            "end": "2026-12-01T14:30:00+01:00",
        },
        approved=False,
    )
    assert result["ok"] is False
    assert result["needs_confirmation"] is True
    after = list_events("2026-12-01")
    assert after["count"] == before["count"]


def test_write_allowed_with_approved_flag():
    result = execute_tool(
        "create_event",
        {
            "title": "Point Alex",
            "start": "2026-12-01T14:00:00+01:00",
            "end": "2026-12-01T14:30:00+01:00",
            "timezone": "Europe/Paris",
        },
        approved=True,
    )
    assert result["ok"] is True
    listing = list_events("2026-12-01")
    titles = {e["title"] for e in listing["events"]}
    assert "Point Alex" in titles


def test_tool_schemas_refuse_write_exposure():
    with pytest.raises(ValueError, match="write tool"):
        tool_schemas(["create_event"])


def test_find_free_slot_read_only_on_busy_day():
    result = find_free_slot("2026-11-25", 30)
    assert result["ok"] is True
    assert result["count"] >= 1
    assert all("start" in s and "end" in s for s in result["slots"])


def test_confirm_action_default_deny():
    action = {"action_id": "a1", "op": "create", "event": {"title": "X"}}
    assert confirm_action(action) is False
    assert confirm_action(action, approve_all=True) is True
    assert confirm_action(action, approve_ids={"a1"}) is True
    assert confirm_action(action, approve_ids={"a2"}) is False


def test_apply_proposal_skips_without_approval():
    proposal = {
        "intent": "schedule",
        "summary": "Create meeting",
        "needs_confirmation": True,
        "actions": [
            {
                "action_id": "a1",
                "op": "create",
                "rationale": "user asked",
                "event": {
                    "title": "Should skip",
                    "start": "2026-12-01T15:00:00+01:00",
                    "end": "2026-12-01T15:30:00+01:00",
                    "timezone": "Europe/Paris",
                },
            }
        ],
    }
    assert validate_proposal(proposal) == []
    out = apply_proposal(proposal, approve_all=False)
    assert out["applied"] == []
    assert len(out["skipped"]) == 1
    listing = list_events("2026-12-01")
    assert all(e.get("title") != "Should skip" for e in listing["events"])


def test_apply_proposal_with_approve_all():
    proposal = {
        "intent": "schedule",
        "summary": "Create meeting",
        "needs_confirmation": True,
        "actions": [
            {
                "action_id": "a1",
                "op": "create",
                "rationale": "user asked",
                "event": {
                    "title": "Approved meet",
                    "start": "2026-12-01T16:00:00+01:00",
                    "end": "2026-12-01T16:30:00+01:00",
                    "timezone": "Europe/Paris",
                },
            }
        ],
    }
    out = apply_proposal(proposal, approve_all=True)
    assert len(out["applied"]) == 1
    assert out["skipped"] == []
    listing = list_events("2026-12-01")
    assert any(e.get("title") == "Approved meet" for e in listing["events"])


def test_validate_proposal_requires_needs_confirmation():
    bad = {
        "intent": "schedule",
        "summary": "x",
        "needs_confirmation": False,
        "actions": [],
    }
    errors = validate_proposal(bad)
    assert any("needs_confirmation" in e for e in errors)


def test_write_tool_names_include_calendar_writes():
    assert "create_event" in WRITE_TOOL_NAMES
    assert "update_event" in WRITE_TOOL_NAMES
    assert "delete_event" in WRITE_TOOL_NAMES
