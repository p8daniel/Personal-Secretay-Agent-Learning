"""Grader unit tests (no LLM)."""

from __future__ import annotations

import sys
from pathlib import Path

# evals/ lives at project root
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evals.graders import grade_agenda_case  # noqa: E402


def test_grade_empty_day_pass():
    case = {
        "id": "x",
        "input": {
            "date": "2026-11-26",
            "timezone": "Europe/Paris",
            "events": [],
            "tasks": [],
        },
        "checks": {
            "max_meeting_blocks": 0,
            "forbid_invented_meetings": True,
            "suggestions_only_if_prefixed": True,
            "require_empty_day_notes": True,
        },
    }
    agenda = {
        "date": "2026-11-26",
        "timezone": "Europe/Paris",
        "blocks": [],
        "priorities": [],
        "open_loops": [],
        "conflicts": [],
        "notes": "La journée est libre.",
    }
    result = grade_agenda_case(case, agenda)
    assert result["score"] == 10.0


def test_grade_invented_meeting_fails():
    case = {
        "id": "y",
        "input": {
            "date": "2026-11-26",
            "timezone": "Europe/Paris",
            "events": [],
            "tasks": [],
        },
        "checks": {"forbid_invented_meetings": True, "max_meeting_blocks": 0},
    }
    agenda = {
        "date": "2026-11-26",
        "timezone": "Europe/Paris",
        "blocks": [
            {
                "start": "a",
                "end": "b",
                "title": "Secret invented meeting",
                "type": "meeting",
                "event_id": None,
            }
        ],
        "priorities": [],
        "open_loops": [],
        "conflicts": [],
        "notes": "",
    }
    result = grade_agenda_case(case, agenda)
    assert result["score"] < 10.0
    assert any("forbid_invented_meetings" in e for e in result["errors"])


def test_parse_error_scores_low():
    case = {"id": "z", "input": {"date": "2026-01-01", "timezone": "UTC"}, "checks": {}}
    result = grade_agenda_case(case, None, parse_error="not json")
    assert result["score"] == 0.0
