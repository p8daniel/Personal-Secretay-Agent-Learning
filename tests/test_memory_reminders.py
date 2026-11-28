"""Unit tests for memory scope + reminder candidate filter (no LLM)."""

from __future__ import annotations

from pathlib import Path

from secretary.memory import (
    clear_dismissals,
    dismiss_task,
    dismissed_task_ids,
    load_memory,
    undismiss_task,
)
from secretary.capabilities.reminders import select_reminder_candidates, validate_reminders


def test_memory_roundtrip(tmp_path: Path):
    path = tmp_path / "memory.json"
    # --- Learn: empty file → empty dismissals ---
    assert dismissed_task_ids(path) == set()

    dismiss_task("tsk_invoice", path=path)
    dismiss_task("tsk_invoice", path=path)  # idempotent
    assert dismissed_task_ids(path) == {"tsk_invoice"}

    mem = load_memory(path)
    assert mem["dismissed_reminder_task_ids"] == ["tsk_invoice"]
    assert mem["updated_at"]

    undismiss_task("tsk_invoice", path=path)
    assert dismissed_task_ids(path) == set()

    dismiss_task("a", path=path)
    dismiss_task("b", path=path)
    clear_dismissals(path=path)
    assert dismissed_task_ids(path) == set()


def test_select_candidates_due_high_and_busy_day():
    tasks = [
        {
            "id": "tsk_eval",
            "title": "Rédiger cas d'eval agenda",
            "due": "2026-11-25",
            "priority": "high",
            "status": "open",
        },
        {
            "id": "tsk_invoice",
            "title": "Envoyer facture freelance",
            "due": "2026-11-25",
            "priority": "medium",
            "status": "open",
        },
        {
            "id": "tsk_readme",
            "title": "Lire playbook security section",
            "due": None,
            "priority": "low",
            "status": "open",
        },
        {
            "id": "tsk_done",
            "title": "Installer venv",
            "due": "2026-11-24",
            "priority": "medium",
            "status": "done",
        },
    ]
    events = [
        {
            "id": "evt_standup",
            "start": "2026-11-25T09:30:00+01:00",
            "end": "2026-11-25T09:45:00+01:00",
            "title": "Daily standup",
        }
    ]
    cands = select_reminder_candidates(
        tasks, events, as_of_date="2026-11-25", dismissed_ids=set()
    )
    ids = {c["id"] for c in cands}
    assert ids == {"tsk_eval", "tsk_invoice"}
    assert "tsk_readme" not in ids
    assert "tsk_done" not in ids


def test_select_excludes_dismissed():
    tasks = [
        {
            "id": "tsk_invoice",
            "title": "Envoyer facture freelance",
            "due": "2026-11-25",
            "priority": "medium",
            "status": "open",
        }
    ]
    cands = select_reminder_candidates(
        tasks,
        [{"start": "2026-11-25T09:00:00+01:00", "end": "2026-11-25T10:00:00+01:00", "title": "X"}],
        as_of_date="2026-11-25",
        dismissed_ids={"tsk_invoice"},
    )
    assert cands == []


def test_validate_reminders_schema_and_forbidden():
    payload = {
        "as_of": "2026-11-25T08:00:00+01:00",
        "reminders": [
            {
                "task_id": "tsk_eval",
                "why_now": "Due today before standup",
                "suggested_when": "avant 09:30",
                "urgency": "high",
            }
        ],
    }
    assert validate_reminders(payload, expected_as_of_prefix="2026-11-25") == []
    errors = validate_reminders(
        payload,
        allowed_task_ids={"tsk_eval"},
        forbidden_task_ids={"tsk_eval"},
    )
    assert any("dismissed" in e for e in errors)
