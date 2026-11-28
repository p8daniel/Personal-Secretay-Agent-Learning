"""Context budget: compact tool results + prune untrusted bodies (Step 11)."""

from __future__ import annotations

import json
from typing import Any

# --- Learn: hard policy (also written in DESIGN) ---
# - Agent loops: max 8 iterations (loop.DEFAULT_MAX_ITERATIONS).
# - Compact tool results EVERY turn before re-injecting into messages.
# - After mail summarize: drop raw bodies; keep summary JSON only.
# - If estimated prompt chars exceed soft budget → raise / ask user to narrow.
MAX_AGENT_TURNS = 8
# Soft char budget for assembled prompt payloads (rough stand-in for tokens≈chars/4).
SOFT_PROMPT_CHAR_BUDGET = 120_000
# Compact aggressively after this many messages in a single agent transcript.
COMPACT_AFTER_MESSAGES = 12


def estimate_chars(obj: Any) -> int:
    """Rough size proxy when provider usage is unavailable."""
    try:
        return len(json.dumps(obj, ensure_ascii=False))
    except (TypeError, ValueError):
        return len(str(obj))


def estimate_tokens_approx(obj: Any) -> int:
    # --- Learn: chars/4 is a rough heuristic — prefer real usage fields ---
    return max(1, estimate_chars(obj) // 4)


def slim_event(event: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": event.get("id"),
        "start": event.get("start"),
        "end": event.get("end"),
        "title": event.get("title"),
        "location": event.get("location"),
        "description": event.get("description"),
    }


def slim_task(task: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": task.get("id"),
        "title": task.get("title"),
        "due": task.get("due"),
        "priority": task.get("priority"),
        "status": task.get("status"),
    }


def slim_email_meta(email: dict[str, Any]) -> dict[str, Any]:
    """Keep headers; drop body after summarization."""
    return {
        "id": email.get("id"),
        "from": email.get("from"),
        "to": email.get("to") or [],
        "subject": email.get("subject"),
        "received_at": email.get("received_at"),
        "body_truncated": bool(email.get("body_truncated")),
        "body": "",  # --- Learn: pruned ---
        "body_pruned": True,
    }


def compact_tool_result(result: dict[str, Any]) -> dict[str, Any]:
    """
    Shrink verbose / fat tool payloads before they re-enter agent context.

    Learn: production mocks are intentionally large; the model only needs slim fields.
    """
    if not result.get("ok", True) or result.get("is_error"):
        # --- Learn: preserve is_error so the model sees tool failure clearly ---
        return {
            "ok": False,
            "is_error": True,
            "tool": result.get("tool"),
            "error": result.get("error"),
        }
    tool = result.get("tool")
    if tool == "list_events":
        return {
            "ok": True,
            "tool": tool,
            "query": result.get("query"),
            "count": result.get("count"),
            "events": [slim_event(e) for e in result.get("events") or []],
        }
    if tool == "list_tasks":
        return {
            "ok": True,
            "tool": tool,
            "query": result.get("query"),
            "count": result.get("count"),
            "tasks": [slim_task(t) for t in result.get("tasks") or []],
        }
    if tool == "list_emails":
        return {
            "ok": True,
            "tool": tool,
            "query": result.get("query"),
            "count": result.get("count"),
            "emails": result.get("emails") or [],
            "meta": {"note": "bodies omitted; untrusted — use get_email"},
        }
    if tool == "get_email":
        email = result.get("email") or {}
        return {
            "ok": True,
            "tool": tool,
            "email": {
                "id": email.get("id"),
                "from": email.get("from"),
                "to": email.get("to") or [],
                "subject": email.get("subject"),
                "received_at": email.get("received_at"),
                "body": email.get("body") or "",
                "body_truncated": bool(email.get("body_truncated")),
            },
            "meta": result.get("meta"),
        }
    if tool == "find_free_slot":
        return {
            "ok": True,
            "tool": tool,
            "query": result.get("query"),
            "count": result.get("count"),
            "slots": result.get("slots") or [],
            "work_hours": result.get("work_hours"),
        }
    return result


def prune_email_bodies_after_summary(
    emails: list[dict[str, Any]],
    summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    After mail summarize: keep summary + headers; drop raw bodies.

    Learn: do not keep 4k×N untrusted bodies around for later turns.
    """
    return {
        "emails": [slim_email_meta(e) for e in emails],
        "summary": summary,
        "meta": {
            "bodies_pruned": True,
            "note": "Raw bodies dropped after summarization (context budget).",
        },
    }


def prune_messages_for_budget(
    messages: list[dict[str, Any]],
    *,
    soft_char_budget: int = SOFT_PROMPT_CHAR_BUDGET,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Light transcript hygiene before another model turn.

    Learn:
    - Never rewrite the latest assistant/tool pair mid-flight incorrectly;
      we only strip get_email bodies from older tool messages.
    - If still over budget → caller should stop (context full).
    """
    out: list[dict[str, Any]] = []
    pruned_tool_msgs = 0
    for msg in messages:
        role = msg.get("role")
        if role == "tool":
            content = msg.get("content")
            cloned = dict(msg)
            if isinstance(content, str) and content.strip().startswith("{"):
                try:
                    payload = json.loads(content)
                except json.JSONDecodeError:
                    out.append(cloned)
                    continue
                if isinstance(payload, dict) and payload.get("tool") == "get_email":
                    email = dict((payload.get("email") or {}))
                    if email.get("body"):
                        email = slim_email_meta(email)
                        payload = dict(payload)
                        payload["email"] = email
                        cloned["content"] = json.dumps(payload, ensure_ascii=False)
                        pruned_tool_msgs += 1
            out.append(cloned)
        else:
            out.append(msg)

    chars = estimate_chars(out)
    meta = {
        "chars": chars,
        "approx_tokens": max(1, chars // 4),
        "pruned_tool_msgs": pruned_tool_msgs,
        "over_budget": chars > soft_char_budget,
        "soft_char_budget": soft_char_budget,
        "max_agent_turns": MAX_AGENT_TURNS,
        "compact_after_messages": COMPACT_AFTER_MESSAGES,
    }
    return out, meta


def measure_tool_payload(result: dict[str, Any]) -> dict[str, Any]:
    """Compare fat tool result vs compacted size (usage lesson)."""
    raw_chars = estimate_chars(result)
    compact = compact_tool_result(result)
    compact_chars = estimate_chars(compact)
    return {
        "tool": result.get("tool"),
        "raw_chars": raw_chars,
        "compact_chars": compact_chars,
        "raw_approx_tokens": estimate_tokens_approx(result),
        "compact_approx_tokens": estimate_tokens_approx(compact),
        "savings_ratio": round(1 - (compact_chars / raw_chars), 3) if raw_chars else 0.0,
    }
