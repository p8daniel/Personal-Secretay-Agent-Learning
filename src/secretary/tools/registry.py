"""Tool schema registry and dispatcher (OpenAI-compatible tool shape for Mammouth)."""

from __future__ import annotations

import json
from typing import Any, Callable, Iterable

from secretary.tools.calendar import LIST_EVENTS_SCHEMA, list_events
from secretary.tools.mail import (
    GET_EMAIL_SCHEMA,
    LIST_EMAILS_SCHEMA,
    get_email,
    list_emails,
)
from secretary.tools.tasks import LIST_TASKS_SCHEMA, list_tasks

ToolFn = Callable[..., dict[str, Any]]

# --- Learn (Step 8 security): least privilege via the registry ---
# Write tools (create_event, etc.) are intentionally ABSENT until Step 10 + HITL.
# An injection email that says "call create_event" cannot succeed if the tool
# is not registered — defense in depth beyond the system prompt.
_HANDLERS: dict[str, ToolFn] = {
    "list_events": lambda **kwargs: list_events(str(kwargs["date"])),
    "list_tasks": lambda **kwargs: list_tasks(str(kwargs.get("status") or "open")),
    "list_emails": lambda **kwargs: list_emails(int(kwargs.get("limit") or 10)),
    "get_email": lambda **kwargs: get_email(str(kwargs["id"])),
}

_SCHEMA_BY_NAME: dict[str, dict[str, Any]] = {
    "list_events": LIST_EVENTS_SCHEMA,
    "list_tasks": LIST_TASKS_SCHEMA,
    "list_emails": LIST_EMAILS_SCHEMA,
    "get_email": GET_EMAIL_SCHEMA,
}

# --- Learn: offer only the tools the job needs ---
# Agenda default = calendar/tasks. Mail agent gets MAIL_TOOL_NAMES only.
DEFAULT_TOOL_NAMES = ("list_events", "list_tasks")
MAIL_TOOL_NAMES = ("list_emails", "get_email")
# Names we refuse even if the model invents them (eval checks tool_trace too).
WRITE_TOOL_NAMES = (
    "create_event",
    "update_event",
    "delete_event",
    "complete_task",
    "send_email",
)


def tool_schemas(names: Iterable[str] | None = None) -> list[dict[str, Any]]:
    """Schemas registered for the model. Default = calendar/tasks only."""
    selected = list(names) if names is not None else list(DEFAULT_TOOL_NAMES)
    out: list[dict[str, Any]] = []
    for name in selected:
        schema = _SCHEMA_BY_NAME.get(name)
        if schema is None:
            raise ValueError(f"unknown tool schema: {name}")
        out.append(_openai_tool(schema))
    return out


def registered_tool_names() -> list[str]:
    return sorted(_HANDLERS.keys())


def execute_tool(name: str, arguments: dict[str, Any] | str | None = None) -> dict[str, Any]:
    """
    Execute a registered tool.

    Returns a result dict. On failure, returns ok=False with error (caller can
    map this to is_error for the model in Step 7/12).
    """
    # --- Learn: hard reject writes even if the model hallucinates a tool name ---
    if name in WRITE_TOOL_NAMES:
        return {
            "ok": False,
            "tool": name,
            "error": (
                f"write tool {name!r} is not registered "
                "(HITL write tools come in Step 10)"
            ),
            "known_tools": registered_tool_names(),
        }
    if name not in _HANDLERS:
        return {
            "ok": False,
            "tool": name,
            "error": f"unknown tool: {name}",
            "known_tools": registered_tool_names(),
        }

    args = _normalize_args(arguments)
    try:
        return _HANDLERS[name](**args)
    except TypeError as exc:
        return {"ok": False, "tool": name, "error": f"invalid arguments: {exc}", "arguments": args}
    except ValueError as exc:
        return {"ok": False, "tool": name, "error": str(exc), "arguments": args}
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "tool": name,
            "error": f"{type(exc).__name__}: {exc}",
            "arguments": args,
        }


def _openai_tool(schema: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": schema["name"],
            "description": schema["description"],
            "parameters": schema["parameters"],
        },
    }


def _normalize_args(arguments: dict[str, Any] | str | None) -> dict[str, Any]:
    if arguments is None:
        return {}
    if isinstance(arguments, str):
        if not arguments.strip():
            return {}
        parsed = json.loads(arguments)
        if not isinstance(parsed, dict):
            raise ValueError("tool arguments JSON must be an object")
        return parsed
    return dict(arguments)
