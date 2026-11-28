#!/usr/bin/env python3
"""
PostToolUse hook — append audit lines for write-like actions (Step 13).

Learn:
- Audit after the fact: who/what tried a write (Bash --approve, Edit/Write, etc.).
- Log to data/audit.log (gitignored) — ids/commands only, never secrets or .env contents.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# agent_demo/ root = parents[2] from .claude/hooks/this_file.py
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_AUDIT_LOG = _PROJECT_ROOT / "data" / "audit.log"

# --- Learn: patterns that look like irreversible / write simulations ---
_WRITEISH_RE = re.compile(
    r"(--approve\b|--approve-id\b|create_event|update_event|delete_event|"
    r"calendar_mutations|propose-schedule.*--approve|organize.*--approve)",
    re.IGNORECASE,
)


def _extract(payload: dict[str, Any]) -> dict[str, Any]:
    tool = str(payload.get("tool_name") or payload.get("tool") or "unknown")
    tool_input = payload.get("tool_input") or payload.get("input") or {}
    if not isinstance(tool_input, dict):
        tool_input = {}
    command = tool_input.get("command") or ""
    path = (
        tool_input.get("file_path")
        or tool_input.get("path")
        or tool_input.get("filePath")
        or tool_input.get("target_file")
        or ""
    )
    return {
        "tool": tool,
        "command": str(command)[:500],
        "path": str(path)[:300],
    }


def _is_writeish(info: dict[str, Any]) -> bool:
    blob = f"{info['tool']} {info['command']} {info['path']}"
    if info["tool"] in {"Edit", "Write", "MultiEdit"}:
        # File edits are write-like; still skip pure docs unless mutations/secrets.
        p = info["path"].replace("\\", "/")
        if "calendar_mutations" in p or p.endswith(".env") or "/data/" in p:
            return True
        # Log all Edit/Write briefly for learning demos (can narrow later).
        return True
    return bool(_WRITEISH_RE.search(blob))


def main() -> int:
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        return 0

    info = _extract(payload)
    if not _is_writeish(info):
        return 0

    # --- Learn: append-only audit — never store API keys or .env bodies ---
    _AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    line = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "hook": "audit_writes",
        "tool": info["tool"],
        "path": info["path"] or None,
        "command": info["command"] or None,
    }
    with _AUDIT_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(f"audit_writes: logged → data/audit.log tool={info['tool']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
