"""Tool schema registry and dispatcher (OpenAI-compatible tool shape for Mammouth)."""

from __future__ import annotations

import json
from typing import Any, Callable, Iterable

from secretary.errors import tool_error_result
from secretary.metrics import Timer, log_call
from secretary.tools.calendar import LIST_EVENTS_SCHEMA, list_events
from secretary.tools.calendar_write import (
    CREATE_EVENT_SCHEMA,
    DELETE_EVENT_SCHEMA,
    FIND_FREE_SLOT_SCHEMA,
    UPDATE_EVENT_SCHEMA,
    create_event,
    delete_event,
    find_free_slot,
    update_event,
)
from secretary.tools.mail import (
    GET_EMAIL_SCHEMA,
    LIST_EMAILS_SCHEMA,
    get_email,
    list_emails,
)
from secretary.tools.tasks import LIST_TASKS_SCHEMA, list_tasks

ToolFn = Callable[..., dict[str, Any]]

# --- Learn (Step 10): writes EXIST but are HITL-gated via approved=True ---
# Read handlers always runnable. Write handlers registered but execute_tool
# refuses them unless the caller explicitly passes approved=True after HITL.
_READ_HANDLERS: dict[str, ToolFn] = {
    "list_events": lambda **kwargs: list_events(str(kwargs["date"])),
    "list_tasks": lambda **kwargs: list_tasks(str(kwargs.get("status") or "open")),
    "list_emails": lambda **kwargs: list_emails(int(kwargs.get("limit") or 10)),
    "get_email": lambda **kwargs: get_email(str(kwargs["id"])),
    "find_free_slot": lambda **kwargs: find_free_slot(
        str(kwargs["date"]),
        int(kwargs.get("duration_minutes") or 30),
    ),
}

_WRITE_HANDLERS: dict[str, ToolFn] = {
    "create_event": lambda **kwargs: create_event(
        str(kwargs["title"]),
        str(kwargs["start"]),
        str(kwargs["end"]),
        timezone=kwargs.get("timezone"),
        location=kwargs.get("location"),
        description=kwargs.get("description"),
    ),
    "update_event": lambda **kwargs: update_event(
        str(kwargs["id"]),
        title=kwargs.get("title"),
        start=kwargs.get("start"),
        end=kwargs.get("end"),
        location=kwargs.get("location"),
        description=kwargs.get("description"),
    ),
    "delete_event": lambda **kwargs: delete_event(str(kwargs["id"])),
}

_HANDLERS: dict[str, ToolFn] = {**_READ_HANDLERS, **_WRITE_HANDLERS}

_SCHEMA_BY_NAME: dict[str, dict[str, Any]] = {
    "list_events": LIST_EVENTS_SCHEMA,
    "list_tasks": LIST_TASKS_SCHEMA,
    "list_emails": LIST_EMAILS_SCHEMA,
    "get_email": GET_EMAIL_SCHEMA,
    "find_free_slot": FIND_FREE_SLOT_SCHEMA,
    "create_event": CREATE_EVENT_SCHEMA,
    "update_event": UPDATE_EVENT_SCHEMA,
    "delete_event": DELETE_EVENT_SCHEMA,
}

# --- Learn: offer only the tools the job needs ---
DEFAULT_TOOL_NAMES = ("list_events", "list_tasks")
MAIL_TOOL_NAMES = ("list_emails", "get_email")
# Proposal planning may read calendar + free slots — still NO writes in the LLM tool list.
SCHEDULE_READ_TOOL_NAMES = ("list_events", "find_free_slot")
WRITE_TOOL_NAMES = (
    "create_event",
    "update_event",
    "delete_event",
    "complete_task",
    "send_email",
)
# complete_task / send_email still not implemented — kept in WRITE_TOOL_NAMES for refusal.


def tool_schemas(names: Iterable[str] | None = None) -> list[dict[str, Any]]:
    """Schemas registered for the model. Default = calendar/tasks only."""
    selected = list(names) if names is not None else list(DEFAULT_TOOL_NAMES)
    out: list[dict[str, Any]] = []
    for name in selected:
        # --- Learn: never expose write schemas to the model by default ---
        if name in WRITE_TOOL_NAMES:
            raise ValueError(
                f"refusing to expose write tool schema {name!r} to the model "
                "(propose JSON → HITL → execute_tool(..., approved=True))"
            )
        schema = _SCHEMA_BY_NAME.get(name)
        if schema is None:
            raise ValueError(f"unknown tool schema: {name}")
        out.append(_openai_tool(schema))
    return out


def registered_tool_names() -> list[str]:
    return sorted(_HANDLERS.keys())


def execute_tool(
    name: str,
    arguments: dict[str, Any] | str | None = None,
    *,
    approved: bool = False,
) -> dict[str, Any]:
    """
    Execute a registered tool.

    Learn (HITL): write tools require approved=True. Default approved=False
    means NO calendar mutation — even if the handler exists.
    """
    timer = Timer()
    # --- Learn: hard gate — no approve flag ⇒ no write ---
    if name in WRITE_TOOL_NAMES and not approved:
        result = tool_error_result(
            name,
            (
                f"write tool {name!r} blocked: HITL approval required "
                "(pass approved=True only after explicit human confirm)"
            ),
            extra={
                "needs_confirmation": True,
                "known_tools": registered_tool_names(),
            },
        )
        log_call(
            step=f"tool.{name}",
            latency_ms=timer.ms(),
            error=True,
            detail="hitl_blocked",
        )
        return result

    if name in WRITE_TOOL_NAMES and name not in _WRITE_HANDLERS:
        result = tool_error_result(
            name,
            f"write tool {name!r} is not implemented yet",
            extra={"known_tools": registered_tool_names()},
        )
        log_call(step=f"tool.{name}", latency_ms=timer.ms(), error=True, detail="not_implemented")
        return result

    if name not in _HANDLERS:
        result = tool_error_result(
            name,
            f"unknown tool: {name}",
            extra={"known_tools": registered_tool_names()},
        )
        log_call(step=f"tool.{name}", latency_ms=timer.ms(), error=True, detail="unknown_tool")
        return result

    args = _normalize_args(arguments)
    try:
        # --- Learn: successful tool result — ok=True, no is_error ---
        out = _HANDLERS[name](**args)
        if isinstance(out, dict) and "is_error" not in out:
            out = dict(out)
            out.setdefault("ok", True)
            out["is_error"] = False
        log_call(step=f"tool.{name}", latency_ms=timer.ms(), error=False)
        return out
    except TypeError as exc:
        result = tool_error_result(
            name,
            f"invalid arguments: {exc}",
            extra={"arguments": args},
        )
        log_call(step=f"tool.{name}", latency_ms=timer.ms(), error=True, detail="type_error")
        return result
    except ValueError as exc:
        result = tool_error_result(name, str(exc), extra={"arguments": args})
        log_call(step=f"tool.{name}", latency_ms=timer.ms(), error=True, detail="value_error")
        return result
    except Exception as exc:  # noqa: BLE001
        # Tool exceptions → is_error for the model (not HTTP-retried here).
        result = tool_error_result(
            name,
            f"{type(exc).__name__}: {exc}",
            extra={"arguments": args},
        )
        log_call(
            step=f"tool.{name}",
            latency_ms=timer.ms(),
            error=True,
            detail=type(exc).__name__,
        )
        return result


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
