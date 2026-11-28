"""Code-grader unit tests (no LLM calls)."""

from __future__ import annotations

import json
from pathlib import Path

from secretary.capabilities.agenda import load_day_context, validate_agenda
from secretary.llm_json import extract_json_object

ROOT = Path(__file__).resolve().parents[1]


def test_load_busy_fixture():
    ctx = load_day_context(ROOT / "fixtures" / "day_context.json")
    assert ctx["date"] == "2026-11-25"
    assert len(ctx["events"]) >= 4
    assert any(t["status"] == "open" for t in ctx["tasks"])


def test_validate_good_agenda():
    agenda = {
        "date": "2026-11-25",
        "timezone": "Europe/Paris",
        "blocks": [
            {
                "start": "2026-11-25T09:30:00+01:00",
                "end": "2026-11-25T09:45:00+01:00",
                "title": "Daily standup",
                "type": "meeting",
                "event_id": "evt_standup",
            }
        ],
        "priorities": ["Préparer la revue design"],
        "open_loops": ["Envoyer facture"],
        "conflicts": [{"summary": "Call Acme chevauche 1:1"}],
        "notes": "Journée chargée.",
    }
    assert validate_agenda(agenda, expected_date="2026-11-25") == []


def test_validate_rejects_bad_type():
    agenda = {
        "date": "2026-11-25",
        "timezone": "Europe/Paris",
        "blocks": [
            {
                "start": "a",
                "end": "b",
                "title": "x",
                "type": "party",
            }
        ],
        "priorities": [],
        "open_loops": [],
        "conflicts": [],
        "notes": "",
    }
    errors = validate_agenda(agenda)
    assert any("type invalid" in e for e in errors)


def test_extract_json_from_fence():
    text = '```json\n{"date": "2026-11-25", "timezone": "Europe/Paris"}\n```'
    obj = extract_json_object(text)
    assert obj["date"] == "2026-11-25"


def test_schema_file_is_json():
    schema_path = ROOT / "evals" / "schemas" / "agenda.output.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    assert schema["title"] == "DailyAgenda"
