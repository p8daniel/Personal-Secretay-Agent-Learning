"""Daily agenda generation from fixtures (Step 4 — no tools yet)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from collections.abc import Callable

from secretary.client import LLMError, complete, complete_stream
from secretary.config import Settings, load_settings
from secretary.prompts import build_agenda_messages
from secretary.streaming import StreamInterrupted

BLOCK_TYPES = frozenset({"meeting", "focus", "break", "travel", "other"})
_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


class AgendaValidationError(ValueError):
    """Agenda JSON failed the code grader."""


def load_day_context(path: Path | str) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("day context must be a JSON object")
    for key in ("date", "timezone", "events", "tasks"):
        if key not in data:
            raise ValueError(f"day context missing required key: {key}")
    return data


def extract_json_object(text: str) -> dict[str, Any]:
    """Parse model text into a JSON object; tolerate optional markdown fences."""
    cleaned = text.strip()
    match = _FENCE_RE.search(cleaned)
    if match:
        cleaned = match.group(1).strip()

    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            raise AgendaValidationError("response is not valid JSON") from None
        try:
            value = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise AgendaValidationError(f"response is not valid JSON: {exc}") from exc

    if not isinstance(value, dict):
        raise AgendaValidationError("JSON root must be an object")
    return value


def validate_agenda(
    agenda: dict[str, Any],
    *,
    expected_date: str | None = None,
    expected_timezone: str | None = None,
) -> list[str]:
    """
    Code-grade the agenda. Returns a list of error strings (empty = pass).
    Does not assert exact prose — only structure and grounding rules.
    """
    errors: list[str] = []
    required = (
        "date",
        "timezone",
        "blocks",
        "priorities",
        "open_loops",
        "conflicts",
        "notes",
    )
    for key in required:
        if key not in agenda:
            errors.append(f"missing field: {key}")

    if errors:
        return errors

    if not isinstance(agenda["date"], str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}", agenda["date"]
    ):
        errors.append("date must be YYYY-MM-DD")
    elif expected_date and agenda["date"] != expected_date:
        errors.append(f"date mismatch: got {agenda['date']!r}, expected {expected_date!r}")

    if not isinstance(agenda["timezone"], str) or not agenda["timezone"].strip():
        errors.append("timezone must be a non-empty string")
    elif expected_timezone and agenda["timezone"] != expected_timezone:
        errors.append(
            f"timezone mismatch: got {agenda['timezone']!r}, expected {expected_timezone!r}"
        )

    if not isinstance(agenda["blocks"], list):
        errors.append("blocks must be an array")
    else:
        for i, block in enumerate(agenda["blocks"]):
            if not isinstance(block, dict):
                errors.append(f"blocks[{i}] must be an object")
                continue
            for field in ("start", "end", "title", "type"):
                if field not in block or not isinstance(block[field], str) or not block[field]:
                    errors.append(f"blocks[{i}].{field} missing or invalid")
            if isinstance(block.get("type"), str) and block["type"] not in BLOCK_TYPES:
                errors.append(f"blocks[{i}].type invalid: {block['type']!r}")

    if not isinstance(agenda["priorities"], list):
        errors.append("priorities must be an array")
    else:
        if len(agenda["priorities"]) > 5:
            errors.append("priorities must have at most 5 items")
        for i, item in enumerate(agenda["priorities"]):
            if not isinstance(item, str) or not item.strip():
                errors.append(f"priorities[{i}] must be a non-empty string")

    if not isinstance(agenda["open_loops"], list):
        errors.append("open_loops must be an array")
    else:
        for i, item in enumerate(agenda["open_loops"]):
            if not isinstance(item, str):
                errors.append(f"open_loops[{i}] must be a string")

    if not isinstance(agenda["conflicts"], list):
        errors.append("conflicts must be an array")
    else:
        for i, item in enumerate(agenda["conflicts"]):
            if not isinstance(item, dict) or not isinstance(item.get("summary"), str):
                errors.append(f"conflicts[{i}] must be an object with summary string")
            elif not item["summary"].strip():
                errors.append(f"conflicts[{i}].summary must be non-empty")

    if not isinstance(agenda["notes"], str):
        errors.append("notes must be a string")

    return errors


def generate_agenda(
    day_context: dict[str, Any],
    *,
    settings: Settings | None = None,
    stream: bool = False,
    on_delta: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Call the LLM and return a validated agenda dict."""
    cfg = settings or load_settings()
    messages = build_agenda_messages(day_context, language=cfg.language)

    if stream:
        # --- Learn: stream for UX; commit assistant only after stream completes ---
        # Partials never enter `messages` history (assembler discards on interrupt).
        try:
            try:
                result = complete_stream(
                    messages,
                    settings=cfg,
                    max_tokens=2048,
                    response_format={"type": "json_object"},
                    on_delta=on_delta,
                )
            except LLMError:
                result = complete_stream(
                    messages,
                    settings=cfg,
                    max_tokens=2048,
                    on_delta=on_delta,
                )
        except StreamInterrupted as exc:
            raise AgendaValidationError(f"stream interrupted: {exc}") from exc
        streamed = True
    else:
        try:
            result = complete(
                messages,
                settings=cfg,
                max_tokens=2048,
                response_format={"type": "json_object"},
            )
        except LLMError:
            # Some gateways reject response_format; retry without it.
            result = complete(messages, settings=cfg, max_tokens=2048)
        streamed = False

    agenda = extract_json_object(result["content"] or "")
    errors = validate_agenda(
        agenda,
        expected_date=str(day_context.get("date")),
        expected_timezone=str(day_context.get("timezone")),
    )
    if errors:
        raise AgendaValidationError("; ".join(errors))

    return {
        "agenda": agenda,
        "usage": result["usage"],
        "model": result["model"],
        "raw_content": result["content"],
        "streamed": streamed,
        # History-safe message — only present after a committed stream/non-stream call.
        "assistant_message": result.get("assistant_message"),
    }
