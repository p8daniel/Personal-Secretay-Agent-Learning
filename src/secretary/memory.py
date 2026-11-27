"""Reminder dismissals — small external JSON only (Step 9 / Phase H)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from secretary.config import project_root

# --- Learn: memory SCOPE is intentional ---
# Agenda/mail stay STATELESS per CLI run (nothing saved from those chats).
# Reminders need a tiny bit of cross-session state: which task ids the user
# dismissed. We store ONLY those ids in a local file — never full chat history.
DEFAULT_MEMORY_PATH = project_root() / "data" / "memory.json"


def memory_path(path: Path | str | None = None) -> Path:
    return Path(path) if path else DEFAULT_MEMORY_PATH


def load_memory(path: Path | str | None = None) -> dict[str, Any]:
    """
    Load dismissals from disk.

    Learn: missing file = empty memory (first run). Do not invent history.
    """
    p = memory_path(path)
    if not p.exists():
        return {"dismissed_reminder_task_ids": [], "updated_at": None}
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("memory file must be a JSON object")
    ids = data.get("dismissed_reminder_task_ids") or []
    if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
        raise ValueError("dismissed_reminder_task_ids must be a list of strings")
    return {
        "dismissed_reminder_task_ids": list(ids),
        "updated_at": data.get("updated_at"),
    }


def dismissed_task_ids(path: Path | str | None = None) -> set[str]:
    """Ids the user asked not to re-remind — filtered OUT before the LLM sees tasks."""
    return set(load_memory(path)["dismissed_reminder_task_ids"])


def dismiss_task(task_id: str, *, path: Path | str | None = None) -> dict[str, Any]:
    """Persist a dismissal. Learn: write the id only — not the whole task/prompt."""
    tid = str(task_id).strip()
    if not tid:
        raise ValueError("task_id must be non-empty")
    mem = load_memory(path)
    ids = list(mem["dismissed_reminder_task_ids"])
    if tid not in ids:
        ids.append(tid)
    return _save(ids, path=path)


def undismiss_task(task_id: str, *, path: Path | str | None = None) -> dict[str, Any]:
    tid = str(task_id).strip()
    mem = load_memory(path)
    ids = [x for x in mem["dismissed_reminder_task_ids"] if x != tid]
    return _save(ids, path=path)


def clear_dismissals(*, path: Path | str | None = None) -> dict[str, Any]:
    return _save([], path=path)


def _save(ids: list[str], *, path: Path | str | None = None) -> dict[str, Any]:
    # --- Learn: bounded file — ids only, no transcripts ---
    # Context does NOT grow unboundedly across sessions because we never append
    # chat turns here; just a small set of strings.
    p = memory_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "dismissed_reminder_task_ids": ids,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload
