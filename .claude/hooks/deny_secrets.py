#!/usr/bin/env python3
"""
PreToolUse hook — block reads/edits of secret files (Step 13).

Learn (Phase I):
- Permissions deny in settings.json is the first gate.
- Hooks enforce non-negotiable rules the model cannot skip.
- Exit code 2 = block the tool call (Claude Code convention).

Reads JSON on stdin (Claude Code hook payload). Relative paths only in docs/skills.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

# --- Learn: match secret filenames, not absolute /Users/... paths ---
_SECRET_NAME_RE = re.compile(
    r"(^|/|\\)("
    r"\.env"
    r"|\.env\.[^/\\]+"
    r"|credentials\.json"
    r"|.*secrets?\.json"
    r")$",
    re.IGNORECASE,
)

_SECRET_IN_CMD_RE = re.compile(
    r"(^|[\s'\"`])("
    r"\.env(?:\.[^\s'\"]+)?"
    r"|credentials\.json"
    r")([\s'\"`]|$)",
    re.IGNORECASE,
)


def _paths_from_input(payload: dict[str, Any]) -> list[str]:
    tool_input = payload.get("tool_input") or payload.get("input") or {}
    if not isinstance(tool_input, dict):
        tool_input = {}
    candidates: list[str] = []
    for key in ("file_path", "path", "filePath", "target_file", "file"):
        val = tool_input.get(key)
        if isinstance(val, str) and val.strip():
            candidates.append(val.strip())
    # Bash / shell may put the path in the command string.
    cmd = tool_input.get("command") or payload.get("command")
    if isinstance(cmd, str):
        candidates.append(cmd)
    return candidates


def is_secret_target(text: str) -> bool:
    # Normalize to forward slashes for matching.
    norm = text.replace("\\", "/")
    if _SECRET_NAME_RE.search(norm):
        return True
    if _SECRET_IN_CMD_RE.search(norm):
        return True
    # Bare basename check.
    name = Path(norm.split()[0] if " " in norm and not norm.startswith(".") else norm).name
    if name == ".env" or name.startswith(".env."):
        return True
    return False


def main() -> int:
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        # --- Learn: fail open on unparseable stdin (avoid breaking the agent) ---
        # Critical denies still covered by settings.json permissions.deny.
        print("deny_secrets: invalid JSON stdin — allowing", file=sys.stderr)
        return 0

    tool = str(payload.get("tool_name") or payload.get("tool") or "")
    for candidate in _paths_from_input(payload):
        if is_secret_target(candidate):
            # --- Learn: exit 2 blocks PreToolUse in Claude Code ---
            reason = (
                f"Blocked {tool or 'tool'}: refusing access to secrets path "
                f"({candidate!r}). Use env vars / OS keychain — never read .env into context."
            )
            print(reason, file=sys.stderr)
            # Optional JSON decision for hosts that read stdout.
            print(
                json.dumps(
                    {
                        "decision": "block",
                        "reason": reason,
                        "hook": "deny_secrets",
                    }
                )
            )
            return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
