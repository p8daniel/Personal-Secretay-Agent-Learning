"""Shared LLM JSON parsing (fenced or bare objects)."""

from __future__ import annotations

import json
import re
from typing import Any

_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


class JsonParseError(ValueError):
    """Model text could not be parsed as a JSON object."""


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
            raise JsonParseError("response is not valid JSON") from None
        try:
            value = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise JsonParseError(f"response is not valid JSON: {exc}") from exc

    if not isinstance(value, dict):
        raise JsonParseError("JSON root must be an object")
    return value
