"""Calendar organize / schedule proposals + HITL apply (Step 10)."""

from __future__ import annotations

from typing import Any

from secretary.client import LLMError, complete
from secretary.config import Settings, load_settings
from secretary.hitl import confirm_action
from secretary.llm_json import JsonParseError, extract_json_object
from secretary.prompts import build_proposal_messages
from secretary.tools.registry import execute_tool

OPS = frozenset({"create", "update", "delete"})
INTENTS = frozenset({"organize", "schedule"})


class ProposalValidationError(ValueError):
    """Proposal JSON failed the code grader."""


def validate_proposal(proposal: dict[str, Any]) -> list[str]:
    """
    Code-grade a proposal.

    Learn: needs_confirmation MUST be true before any write — graders enforce it.
    """
    errors: list[str] = []
    if proposal.get("intent") not in INTENTS:
        errors.append("intent must be organize|schedule")
    if not isinstance(proposal.get("summary"), str) or not str(proposal["summary"]).strip():
        errors.append("summary must be a non-empty string")

    # --- Learn: soft gate in the artifact itself ---
    if proposal.get("needs_confirmation") is not True:
        errors.append("needs_confirmation must be true (HITL required before writes)")

    actions = proposal.get("actions")
    if not isinstance(actions, list):
        errors.append("actions must be an array")
        return errors

    seen_ids: set[str] = set()
    for i, action in enumerate(actions):
        prefix = f"actions[{i}]"
        if not isinstance(action, dict):
            errors.append(f"{prefix} must be an object")
            continue
        aid = action.get("action_id")
        if not isinstance(aid, str) or not aid.strip():
            errors.append(f"{prefix}.action_id missing or invalid")
        elif aid in seen_ids:
            errors.append(f"duplicate action_id: {aid!r}")
        else:
            seen_ids.add(aid)

        op = action.get("op")
        if op not in OPS:
            errors.append(f"{prefix}.op must be create|update|delete")
        if not isinstance(action.get("rationale"), str) or not str(action["rationale"]).strip():
            errors.append(f"{prefix}.rationale missing or invalid")

        event = action.get("event")
        if not isinstance(event, dict):
            errors.append(f"{prefix}.event must be an object")
            continue
        if op == "create":
            for field in ("title", "start", "end", "timezone"):
                if not isinstance(event.get(field), str) or not str(event[field]).strip():
                    errors.append(f"{prefix}.event.{field} required for create")
        if op in {"update", "delete"}:
            if not isinstance(event.get("id"), str) or not str(event["id"]).strip():
                errors.append(f"{prefix}.event.id required for {op}")

    return errors


def generate_proposal(
    *,
    intent: str,
    user_request: str,
    events: list[dict[str, Any]],
    free_slots: list[dict[str, Any]] | None = None,
    date: str | None = None,
    timezone: str = "Europe/Paris",
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Ask the LLM for a structured proposal (no writes)."""
    if intent not in INTENTS:
        raise ValueError(f"intent must be organize|schedule, got {intent!r}")
    cfg = settings or load_settings()
    messages = build_proposal_messages(
        intent=intent,
        user_request=user_request,
        events=events,
        free_slots=free_slots or [],
        date=date,
        timezone=timezone,
        language=cfg.language,
    )

    try:
        result = complete(
            messages,
            settings=cfg,
            max_tokens=2048,
            response_format={"type": "json_object"},
        )
    except LLMError:
        result = complete(messages, settings=cfg, max_tokens=2048)

    try:
        proposal = extract_json_object(result["content"])
    except JsonParseError as exc:
        raise ProposalValidationError(str(exc)) from exc
    # Force the HITL flag even if the model forgets — still validate.
    proposal["needs_confirmation"] = True
    if "intent" not in proposal:
        proposal["intent"] = intent

    errors = validate_proposal(proposal)
    if errors:
        raise ProposalValidationError("; ".join(errors))

    return {
        "proposal": proposal,
        "usage": result["usage"],
        "model": result["model"],
        "raw_content": result["content"],
    }


def apply_proposal(
    proposal: dict[str, Any],
    *,
    approve_all: bool = False,
    approve_ids: set[str] | None = None,
    interactive: bool = False,
) -> dict[str, Any]:
    """
    Apply approved actions via write tools.

    Learn: each write goes through execute_tool(..., approved=True) ONLY after
    confirm_action returns True. Denied actions are listed in `skipped`.
    """
    errors = validate_proposal(proposal)
    if errors:
        raise ProposalValidationError("; ".join(errors))

    applied: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []

    for action in proposal.get("actions") or []:
        aid = str(action.get("action_id") or "")
        # --- Learn: HITL check BEFORE any mutation ---
        if not confirm_action(
            action,
            approve_all=approve_all,
            approve_ids=approve_ids,
            interactive=interactive,
        ):
            skipped.append(
                {
                    "action_id": aid,
                    "op": action.get("op"),
                    "reason": "hitl_denied_or_not_approved",
                }
            )
            continue

        tool_name, args = _action_to_tool(action)
        # --- Learn: approved=True is the only key that unlocks writes ---
        result = execute_tool(tool_name, args, approved=True)
        entry = {
            "action_id": aid,
            "op": action.get("op"),
            "tool": tool_name,
            "result": result,
        }
        if result.get("ok"):
            applied.append(entry)
        else:
            failed.append(entry)

    return {
        "applied": applied,
        "skipped": skipped,
        "failed": failed,
        "needs_confirmation_was": True,
    }


def _action_to_tool(action: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    op = action.get("op")
    event = dict(action.get("event") or {})
    if op == "create":
        return (
            "create_event",
            {
                "title": event.get("title"),
                "start": event.get("start"),
                "end": event.get("end"),
                "timezone": event.get("timezone"),
                "location": event.get("location"),
                "description": event.get("description"),
            },
        )
    if op == "update":
        args = {"id": event.get("id")}
        for key in ("title", "start", "end", "location", "description"):
            if key in event and event[key] is not None:
                args[key] = event[key]
        return "update_event", args
    if op == "delete":
        return "delete_event", {"id": event.get("id")}
    raise ProposalValidationError(f"unsupported op: {op!r}")
