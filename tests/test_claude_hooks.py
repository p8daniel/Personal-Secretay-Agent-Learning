"""Verify Claude Code hook scripts (Step 13) — no Claude Code binary required."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DENY = ROOT / ".claude" / "hooks" / "deny_secrets.py"
AUDIT = ROOT / ".claude" / "hooks" / "audit_writes.py"
SETTINGS = ROOT / ".claude" / "settings.json"


def _run_hook(script: Path, payload: dict) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        cwd=str(ROOT),
        check=False,
    )


def test_settings_deny_env_present():
    data = json.loads(SETTINGS.read_text(encoding="utf-8"))
    deny = data["permissions"]["deny"]
    # --- Learn: settings deny is the static gate ---
    assert any(".env" in rule for rule in deny)
    assert data["permissions"]["defaultMode"] in {"default", "acceptEdits", "plan"}


def test_deny_secrets_blocks_read_env():
    proc = _run_hook(
        DENY,
        {
            "tool_name": "Read",
            "tool_input": {"file_path": ".env"},
        },
    )
    # --- Learn: exit 2 = block ---
    assert proc.returncode == 2
    assert "block" in proc.stdout.lower() or "Blocked" in proc.stderr


def test_deny_secrets_blocks_nested_env():
    proc = _run_hook(
        DENY,
        {
            "tool_name": "Read",
            "tool_input": {"file_path": "config/.env.production"},
        },
    )
    assert proc.returncode == 2


def test_deny_secrets_allows_normal_file():
    proc = _run_hook(
        DENY,
        {
            "tool_name": "Read",
            "tool_input": {"file_path": "src/secretary/cli.py"},
        },
    )
    assert proc.returncode == 0


def test_deny_secrets_blocks_bash_cat_env():
    proc = _run_hook(
        DENY,
        {
            "tool_name": "Bash",
            "tool_input": {"command": "cat .env | head"},
        },
    )
    assert proc.returncode == 2


def test_audit_writes_logs_approve():
    audit_path = ROOT / "data" / "audit.log"
    before = audit_path.read_text(encoding="utf-8") if audit_path.exists() else ""
    proc = _run_hook(
        AUDIT,
        {
            "tool_name": "Bash",
            "tool_input": {
                "command": (
                    "python -m secretary propose-schedule 'x' "
                    "--date 2026-12-01 --approve"
                )
            },
        },
    )
    assert proc.returncode == 0
    after = audit_path.read_text(encoding="utf-8")
    assert len(after) > len(before)
    assert "audit_writes" in after
    assert "--approve" in after.splitlines()[-1]
