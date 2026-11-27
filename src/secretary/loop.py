"""Agent / workflow loops for daily agenda (Step 7)."""

from __future__ import annotations

import json
from typing import Any, Literal

from secretary.agenda import (
    AgendaValidationError,
    extract_json_object,
    generate_agenda,
    validate_agenda,
)
from secretary.client import LLMError, complete
from secretary.config import Settings, load_settings
from secretary.prompts import AGENDA_SYSTEM_PROMPT
from secretary.tools import execute_tool, tool_schemas
from secretary.tools.calendar import list_events
from secretary.tools.tasks import list_tasks

Mode = Literal["workflow", "agent"]

DEFAULT_MAX_ITERATIONS = 8


class LoopError(RuntimeError):
    """Agent/workflow loop failed or hit the iteration cap."""


def generate_agenda_for_date(
    date_str: str,
    *,
    mode: Mode = "workflow",
    timezone: str | None = None,
    settings: Settings | None = None,
    max_iterations: int = DEFAULT_MAX_ITERATIONS,
) -> dict[str, Any]:
    """
    Build a validated daily agenda.

    workflow: deterministic tools then summarize (no model tool choice).
    agent: model may call list_events / list_tasks, then must return agenda JSON.
    """
    cfg = settings or load_settings()
    tz = timezone or cfg.timezone

    if mode == "workflow":
        return _workflow_agenda(date_str, timezone=tz, settings=cfg)
    if mode == "agent":
        return _agent_agenda(
            date_str,
            timezone=tz,
            settings=cfg,
            max_iterations=max_iterations,
        )
    raise ValueError(f"unknown mode: {mode!r}")


def _workflow_agenda(
    date_str: str,
    *,
    timezone: str,
    settings: Settings,
) -> dict[str, Any]:
    """Fixed path: list_events → list_tasks → structured agenda."""
    events_result = list_events(date_str)
    tasks_result = list_tasks("open")
    if not events_result.get("ok"):
        raise LoopError(f"list_events failed: {events_result.get('error')}")
    if not tasks_result.get("ok"):
        raise LoopError(f"list_tasks failed: {tasks_result.get('error')}")

    day_context = {
        "date": date_str,
        "timezone": timezone,
        "events": [_slim_event(e) for e in events_result.get("events") or []],
        "tasks": [_slim_task(t) for t in tasks_result.get("tasks") or []],
    }
    result = generate_agenda(day_context, settings=settings)
    result["mode"] = "workflow"
    result["tool_trace"] = [
        {"tool": "list_events", "ok": True, "count": events_result.get("count")},
        {"tool": "list_tasks", "ok": True, "count": tasks_result.get("count")},
    ]
    return result


def _agent_agenda(
    date_str: str,
    *,
    timezone: str,
    settings: Settings,
    max_iterations: int,
) -> dict[str, Any]:
    """Model-driven tool loop with a hard iteration cap."""
    lang_line = (
        "Réponds en français."
        if settings.language.lower().startswith("fr")
        else "Respond in English."
    )
    system = (
        AGENDA_SYSTEM_PROMPT
        + "\n"
        + lang_line
        + "\n\n"
        + "Pour préparer l'agenda, appelle d'abord les outils `list_events` et `list_tasks` "
        + "si tu n'as pas encore les données. N'invente pas d'événements. "
        + "Quand tu as assez d'information, renvoie UNIQUEMENT le JSON d'agenda final "
        + "(plus d'appels d'outils)."
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": (
                f"Prépare l'agenda pour la date {date_str} "
                f"(timezone {timezone}). Utilise les outils disponibles."
            ),
        },
    ]

    tools = tool_schemas()
    tool_trace: list[dict[str, Any]] = []
    usage_total = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
    }
    model = settings.model

    for iteration in range(1, max_iterations + 1):
        # After tools have been used, prefer a final JSON answer.
        use_json_format = any(t.get("tool") for t in tool_trace)
        try:
            result = complete(
                messages,
                settings=settings,
                tools=tools,
                tool_choice="auto",
                max_tokens=2048,
                response_format={"type": "json_object"} if use_json_format else None,
            )
        except LLMError:
            result = complete(
                messages,
                settings=settings,
                tools=tools,
                tool_choice="auto",
                max_tokens=2048,
            )

        _accumulate_usage(usage_total, result.get("usage"))
        model = result.get("model") or model
        assistant_message = result["assistant_message"]
        messages.append(assistant_message)

        tool_calls = result.get("tool_calls") or []
        if tool_calls:
            for call in tool_calls:
                name, args, call_id = _parse_tool_call(call)
                tool_result = execute_tool(name, args)
                tool_trace.append(
                    {
                        "iteration": iteration,
                        "tool": name,
                        "arguments": args,
                        "ok": bool(tool_result.get("ok", True)),
                        "count": tool_result.get("count"),
                    }
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call_id,
                        "content": json.dumps(
                            _compact_tool_result(tool_result),
                            ensure_ascii=False,
                        ),
                    }
                )
            continue

        content = result.get("content") or ""
        if not content.strip():
            raise LoopError(
                f"agent returned empty content at iteration {iteration} "
                f"(finish_reason={result.get('finish_reason')})"
            )

        agenda = extract_json_object(content)
        errors = validate_agenda(
            agenda,
            expected_date=date_str,
            expected_timezone=timezone,
        )
        if errors:
            raise AgendaValidationError("; ".join(errors))

        return {
            "agenda": agenda,
            "usage": usage_total,
            "model": model,
            "raw_content": content,
            "mode": "agent",
            "iterations": iteration,
            "tool_trace": tool_trace,
        }

    raise LoopError(
        f"agent exceeded max_iterations={max_iterations} without a final agenda JSON"
    )


def _parse_tool_call(call: dict[str, Any]) -> tuple[str, dict[str, Any], str]:
    call_id = str(call.get("id") or "")
    function = call.get("function") or {}
    name = str(function.get("name") or "")
    raw_args = function.get("arguments") or {}
    if isinstance(raw_args, str):
        args = json.loads(raw_args) if raw_args.strip() else {}
    elif isinstance(raw_args, dict):
        args = raw_args
    else:
        raise LoopError(f"unsupported tool arguments type: {type(raw_args)!r}")
    if not name:
        raise LoopError(f"tool call missing name: {call!r}")
    if not call_id:
        # Some gateways omit ids; synthesize a stable-enough one for pairing.
        call_id = f"call_{name}"
    return name, args, call_id


def _slim_event(event: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": event.get("id"),
        "start": event.get("start"),
        "end": event.get("end"),
        "title": event.get("title"),
        "location": event.get("location"),
        "description": event.get("description"),
    }


def _slim_task(task: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": task.get("id"),
        "title": task.get("title"),
        "due": task.get("due"),
        "priority": task.get("priority"),
        "status": task.get("status"),
    }


def _compact_tool_result(result: dict[str, Any]) -> dict[str, Any]:
    """Shrink verbose tool payloads before sending back into the agent context."""
    if not result.get("ok", True):
        return {
            "ok": False,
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
            "events": [_slim_event(e) for e in result.get("events") or []],
        }
    if tool == "list_tasks":
        return {
            "ok": True,
            "tool": tool,
            "query": result.get("query"),
            "count": result.get("count"),
            "tasks": [_slim_task(t) for t in result.get("tasks") or []],
        }
    return result


def _accumulate_usage(total: dict[str, int], usage: dict[str, Any] | None) -> None:
    if not usage:
        return
    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
        value = usage.get(key)
        if isinstance(value, int):
            total[key] = total.get(key, 0) + value
