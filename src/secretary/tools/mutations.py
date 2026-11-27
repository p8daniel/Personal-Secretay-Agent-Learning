"""Calendar mutation overlay — fixtures stay immutable (Step 10)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from secretary.config import project_root

# --- Learn: never mutate fixtures in place ---
# Writes land in a gitignored overlay so demos are reversible and safe.
DEFAULT_MUTATIONS_PATH = project_root() / "data" / "calendar_mutations.json"


def mutations_path(path: Path | str | None = None) -> Path:
    return Path(path) if path else DEFAULT_MUTATIONS_PATH


def load_mutations(path: Path | str | None = None) -> dict[str, Any]:
    p = mutations_path(path)
    if not p.exists():
        return {"created": [], "updated": {}, "deleted": []}
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("mutations file must be a JSON object")
    return {
        "created": list(data.get("created") or []),
        "updated": dict(data.get("updated") or {}),
        "deleted": list(data.get("deleted") or []),
    }


def save_mutations(data: dict[str, Any], *, path: Path | str | None = None) -> dict[str, Any]:
    p = mutations_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "created": list(data.get("created") or []),
        "updated": dict(data.get("updated") or {}),
        "deleted": list(data.get("deleted") or []),
    }
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def clear_mutations(*, path: Path | str | None = None) -> dict[str, Any]:
    return save_mutations({"created": [], "updated": {}, "deleted": []}, path=path)


def merge_calendar_events(
    base_events: list[dict[str, Any]],
    mutations: dict[str, Any],
) -> list[dict[str, Any]]:
    """Apply overlay: delete → update → append creates."""
    deleted = {str(x) for x in (mutations.get("deleted") or [])}
    updated = dict(mutations.get("updated") or {})
    created = list(mutations.get("created") or [])

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for event in base_events:
        eid = str(event.get("id") or "")
        if not eid or eid in deleted:
            continue
        merged = dict(event)
        if eid in updated and isinstance(updated[eid], dict):
            merged.update(updated[eid])
            merged["id"] = eid
        out.append(merged)
        seen.add(eid)

    for event in created:
        eid = str(event.get("id") or "")
        if not eid or eid in deleted or eid in seen:
            continue
        out.append(dict(event))
        seen.add(eid)
    return out
