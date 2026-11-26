"""System prompts, few-shots, and XML user payloads (Step 4)."""

from __future__ import annotations

import json
from typing import Any

AGENDA_SYSTEM_PROMPT = """Tu es un secrétaire personnel local.
Tu prépares l'agenda du jour à partir UNIQUEMENT des données fournies dans les balises XML.
Tu réponds en français sauf si on te demande explicitement une autre langue.

Règles:
- Renvoie UNIQUEMENT un objet JSON valide (pas de markdown, pas de texte autour).
- N'invente aucun rendez-vous. Chaque bloc `meeting` doit correspondre à un événement fourni.
- Si deux événements se chevauchent, décris le conflit dans `conflicts` (tableau d'objets `{ "summary": "..." }`).
- `priorities`: 1 à 5 puces ancrées dans les événements/tâches du jour (ignore les tâches `done`).
- `open_loops`: décisions / tâches ouvertes qui restent à traiter (peut être vide).
- Jour vide: `blocks` vide ou seulement des suggestions de focus dont le `title` commence par `[suggestion]`, et `notes` indique que la journée est libre.
- `notes`: au plus deux phrases (peut être "").

Schéma JSON attendu:
{
  "date": "YYYY-MM-DD",
  "timezone": "IANA",
  "blocks": [
    {
      "start": "ISO-8601",
      "end": "ISO-8601",
      "title": "string",
      "type": "meeting|focus|break|travel|other",
      "event_id": "string|null"
    }
  ],
  "priorities": ["string"],
  "open_loops": ["string"],
  "conflicts": [{ "summary": "string" }],
  "notes": "string"
}
"""

# Few-shot: show exact shape rather than describing it (playbook Phase B).
_FEW_SHOT_INPUT = {
    "date": "2026-01-10",
    "timezone": "Europe/Paris",
    "events": [
        {
            "id": "e1",
            "start": "2026-01-10T09:00:00+01:00",
            "end": "2026-01-10T09:30:00+01:00",
            "title": "Standup",
            "location": None,
            "description": None,
        },
        {
            "id": "e2",
            "start": "2026-01-10T09:15:00+01:00",
            "end": "2026-01-10T10:00:00+01:00",
            "title": "Interview candidat",
            "location": None,
            "description": "Chevauche le standup",
        },
    ],
    "tasks": [
        {
            "id": "t1",
            "title": "Préparer questions interview",
            "due": "2026-01-10",
            "priority": "high",
            "status": "open",
        }
    ],
}

_FEW_SHOT_OUTPUT = {
    "date": "2026-01-10",
    "timezone": "Europe/Paris",
    "blocks": [
        {
            "start": "2026-01-10T09:00:00+01:00",
            "end": "2026-01-10T09:30:00+01:00",
            "title": "Standup",
            "type": "meeting",
            "event_id": "e1",
        },
        {
            "start": "2026-01-10T09:15:00+01:00",
            "end": "2026-01-10T10:00:00+01:00",
            "title": "Interview candidat",
            "type": "meeting",
            "event_id": "e2",
        },
    ],
    "priorities": [
        "Gérer le chevauchement standup / interview",
        "Préparer les questions d'interview (tâche high)",
    ],
    "open_loops": ["Confirmer si le standup peut être raccourci"],
    "conflicts": [
        {
            "summary": "Standup (09:00-09:30) chevauche Interview candidat (09:15-10:00)"
        }
    ],
    "notes": "Deux réunions se chevauchent le matin; traiter la tâche high avant l'interview.",
}


def build_agenda_messages(
    day_context: dict[str, Any],
    *,
    language: str = "fr",
) -> list[dict[str, str]]:
    """Build chat messages: system + few-shot + real day context in XML."""
    lang_line = (
        "Réponds en français."
        if language.lower().startswith("fr")
        else "Respond in English."
    )

    system = AGENDA_SYSTEM_PROMPT + "\n" + lang_line

    few_shot_user = _wrap_day_context(_FEW_SHOT_INPUT)
    few_shot_assistant = json.dumps(_FEW_SHOT_OUTPUT, ensure_ascii=False)

    user = _wrap_day_context(day_context)

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": few_shot_user},
        {"role": "assistant", "content": few_shot_assistant},
        {"role": "user", "content": user},
    ]


def _wrap_day_context(day_context: dict[str, Any]) -> str:
    date = day_context.get("date", "")
    timezone = day_context.get("timezone", "")
    events = day_context.get("events", [])
    tasks = day_context.get("tasks", [])

    # XML tags separate instructions from data (playbook Phase B).
    return (
        f"<request>\nPrépare l'agenda pour la date {date} ({timezone}).\n</request>\n"
        f"<calendar>\n{json.dumps(events, ensure_ascii=False, indent=2)}\n</calendar>\n"
        f"<tasks>\n{json.dumps(tasks, ensure_ascii=False, indent=2)}\n</tasks>\n"
    )
