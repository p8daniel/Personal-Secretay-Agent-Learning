"""Mammouth OpenAI-compatible chat client (pinned model via settings)."""

from __future__ import annotations

from typing import Any

import httpx

from secretary.config import Settings, load_settings

DEFAULT_TIMEOUT_S = 60.0


class LLMError(RuntimeError):
    """Terminal or unexpected LLM/API failure."""


def complete(
    messages: list[dict[str, Any]],
    *,
    settings: Settings | None = None,
    model: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    response_format: dict[str, Any] | None = None,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: str | dict[str, Any] | None = None,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> dict[str, Any]:
    """
    Call POST {base}/chat/completions and return a normalized result:

        {
          "content": str | None,
          "tool_calls": list | None,
          "assistant_message": dict,  # full message to append to history
          "finish_reason": str | None,
          "model": str,
          "usage": {...},
          "raw": <full JSON>,
        }
    """
    cfg = settings or load_settings()
    pinned_model = model or cfg.model

    payload: dict[str, Any] = {
        "model": pinned_model,
        "messages": messages,
    }
    if temperature is not None:
        payload["temperature"] = temperature
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    if response_format is not None:
        payload["response_format"] = response_format
    # Send tools alongside messages so the model can emit tool_calls this turn.
    if tools is not None:
        payload["tools"] = tools
    if tool_choice is not None:
        payload["tool_choice"] = tool_choice

    url = f"{cfg.mammouth_base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {cfg.mammouth_api_key}",
        "Content-Type": "application/json",
    }

    try:
        with httpx.Client(timeout=timeout_s) as client:
            response = client.post(url, headers=headers, json=payload)
    except httpx.TimeoutException as exc:
        raise LLMError(f"LLM request timed out after {timeout_s}s") from exc
    except httpx.HTTPError as exc:
        raise LLMError(f"LLM transport error: {exc}") from exc

    if response.status_code in {401, 403}:
        raise LLMError(
            f"LLM auth failed ({response.status_code}). Check MAMMOUTH_API_KEY."
        )
    if response.status_code == 400:
        raise LLMError(f"LLM bad request (400): {_safe_body(response)}")
    if response.status_code in {429, 529}:
        raise LLMError(
            f"LLM rate-limited or overloaded ({response.status_code}); retry later."
        )
    if response.status_code >= 500:
        raise LLMError(f"LLM server error ({response.status_code}): {_safe_body(response)}")
    if response.status_code >= 400:
        raise LLMError(f"LLM error ({response.status_code}): {_safe_body(response)}")

    try:
        data = response.json()
    except ValueError as exc:
        raise LLMError("LLM returned non-JSON body") from exc

    choices = data.get("choices") or []
    if not choices:
        raise LLMError(f"LLM response missing choices: {data!r}")

    choice = choices[0]
    message = choice.get("message") or {}
    content = _extract_content(message)
    tool_calls = message.get("tool_calls") or None
    usage = data.get("usage") or {}

    # Preserve the FULL assistant message for history (content + tool_calls).
    # Do not strip fields: the loop must append this object unchanged.
    assistant_message = dict(message)
    if "role" not in assistant_message:
        assistant_message["role"] = "assistant"

    return {
        "content": content,
        "tool_calls": tool_calls,
        "assistant_message": assistant_message,  # pass-through for messages.append(...)
        "finish_reason": choice.get("finish_reason"),
        "model": data.get("model") or pinned_model,
        "usage": {
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "total_tokens": usage.get("total_tokens"),
        },
        "raw": data,
    }


def _extract_content(message: dict[str, Any]) -> str | None:
    content = message.get("content")
    if content is None:
        return None
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                parts.append(part.get("text") or "")
            elif isinstance(part, str):
                parts.append(part)
        return "".join(parts)
    return str(content)


def _safe_body(response: httpx.Response) -> str:
    text = response.text.strip()
    if len(text) > 500:
        return text[:500] + "…"
    return text or "<empty>"
