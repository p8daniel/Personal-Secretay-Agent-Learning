"""Tool schema registry and dispatcher (OpenAI-compatible tool shape for Mammouth)."""

from __future__ import annotations

import json
from typing import Any, Callable

from secretary.tools.calendar import LIST_EVENTS_SCHEMA, list_events
from secretary.tools.tasks import LIST_TASKS_SCHEMA, list_tasks

ToolFn = Callable[..., dict[str, Any]]

_HANDLERS: dict[str, ToolFn] = {
    "list_events": lambda **kwargs: list_events(str(kwargs["date"])),
    "list_tasks": lambda **kwargs: list_tasks(str(kwargs.get("status") or "open")),
}


def tool_schemas() -> list[dict[str, Any]]:
    """Schemas registered for the model (read-only tools in Step 6)."""
    return [
        _openai_tool(LIST_EVENTS_SCHEMA),
        _openai_tool(LIST_TASKS_SCHEMA),
    ]


def registered_tool_names() -> list[str]:
    return sorted(_HANDLERS.keys())


def execute_tool(name: str, arguments: dict[str, Any] | str | None = None) -> dict[str, Any]:
    """
    Execute a registered tool.

    Returns a result dict. On failure, returns ok=False with error (caller can
    map this to is_error for the model in Step 7/12).
    """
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
