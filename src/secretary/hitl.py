"""Human-in-the-loop confirmation helpers (Step 10 / Phase G)."""

from __future__ import annotations

import sys
from typing import Any, Callable, TextIO


class HitlDenied(RuntimeError):
    """User refused a write action."""


ConfirmFn = Callable[[dict[str, Any]], bool]


def confirm_action(
    action: dict[str, Any],
    *,
    approve_all: bool = False,
    approve_ids: set[str] | None = None,
    interactive: bool = False,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
) -> bool:
    """
    Decide whether a single proposal action may run write tools.

    Learn (HITL):
    - Default is DENY (safe).
    - approve_all / approve_ids come from explicit CLI flags.
    - interactive=True asks `y/N` on the TTY — never auto-yes.
    """
    action_id = str(action.get("action_id") or "")

    # --- Learn: explicit flags are the only non-interactive yes ---
    if approve_all:
        return True
    if approve_ids and action_id and action_id in approve_ids:
        return True

    if not interactive:
        return False

    out = stdout or sys.stderr
    inp = stdin or sys.stdin
    _print_action(action, file=out)
    out.write("Approve this write? [y/N] ")
    out.flush()
    answer = inp.readline()
    if not answer:
        return False
    return answer.strip().lower() in {"y", "yes"}


def _print_action(action: dict[str, Any], *, file: TextIO) -> None:
    op = action.get("op")
    aid = action.get("action_id")
    rationale = action.get("rationale") or ""
    event = action.get("event") or {}
    file.write(f"\n--- HITL proposal action {aid} ({op}) ---\n")
    file.write(f"rationale: {rationale}\n")
    file.write(f"event: {event}\n")
