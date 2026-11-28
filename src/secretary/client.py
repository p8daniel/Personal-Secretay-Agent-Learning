"""Mammouth OpenAI-compatible chat client (pinned model via settings)."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from typing import Any

import httpx

from secretary.config import Settings, load_settings
from secretary.errors import (
    DEFAULT_MAX_ATTEMPTS,
    FailureClass,
    LLMError,
    call_with_retries,
    classify_http_status,
)
from secretary.metrics import Timer, log_call
from secretary.streaming import StreamAssembler, StreamInterrupted

DEFAULT_TIMEOUT_S = 60.0

# --- Learn: test hook to simulate a one-shot 429 then recover ---
# Set via set_rate_limit_simulator(...); production leaves this None.
_rate_limit_simulator: Callable[[], None] | None = None


def set_rate_limit_simulator(hook: Callable[[], None] | None) -> None:
    """Install/clear a pre-request hook (tests inject a single 429)."""
    global _rate_limit_simulator
    _rate_limit_simulator = hook


class OnceRateLimitSimulator:
    """
    Fail the first N calls with retriable 429, then succeed.

    Learn: proves call_with_retries recovers without hammering forever.
    """

    def __init__(self, fail_times: int = 1, *, retry_after_s: float = 0.01) -> None:
        self.fail_times = fail_times
        self.retry_after_s = retry_after_s
        self.calls = 0

    def __call__(self) -> None:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise LLMError(
                f"simulated rate limit (429) call={self.calls}",
                status_code=429,
                retriable=True,
                retry_after_s=self.retry_after_s,
            )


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
    step: str = "llm.complete",
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> dict[str, Any]:
    """
    Call POST {base}/chat/completions and return a normalized result.

    Learn: retriable HTTP failures use backoff (max_attempts); terminal raise once.
    Each attempt (and the final outcome) emits a metrics log line.
    """
    cfg = settings or load_settings()
    pinned_model = model or cfg.model
    payload = _build_payload(
        messages,
        pinned_model=pinned_model,
        temperature=temperature,
        max_tokens=max_tokens,
        response_format=response_format,
        tools=tools,
        tool_choice=tool_choice,
        stream=False,
    )

    url = f"{cfg.mammouth_base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {cfg.mammouth_api_key}",
        "Content-Type": "application/json",
    }

    def _once() -> dict[str, Any]:
        timer = Timer()
        try:
            # --- Learn: simulator runs before the real HTTP call ---
            if _rate_limit_simulator is not None:
                _rate_limit_simulator()

            with httpx.Client(timeout=timeout_s) as client:
                response = client.post(url, headers=headers, json=payload)
            _raise_for_status(response)
            try:
                data = response.json()
            except ValueError as exc:
                raise LLMError(
                    "LLM returned non-JSON body",
                    status_code=response.status_code,
                    retriable=False,
                ) from exc
            result = _normalize_completion(data, pinned_model=pinned_model)
            usage = result.get("usage") or {}
            log_call(
                step=step,
                latency_ms=timer.ms(),
                prompt_tokens=usage.get("prompt_tokens"),
                completion_tokens=usage.get("completion_tokens"),
                total_tokens=usage.get("total_tokens"),
                error=False,
                status_code=response.status_code,
            )
            return result
        except LLMError as exc:
            log_call(
                step=step,
                latency_ms=timer.ms(),
                error=True,
                status_code=exc.status_code,
                detail=str(exc),
            )
            raise
        except httpx.TimeoutException as exc:
            err = LLMError(
                f"LLM request timed out after {timeout_s}s",
                retriable=True,
            )
            log_call(step=step, latency_ms=timer.ms(), error=True, detail=str(err))
            raise err from exc
        except httpx.HTTPError as exc:
            err = LLMError(f"LLM transport error: {exc}", retriable=True)
            log_call(step=step, latency_ms=timer.ms(), error=True, detail=str(err))
            raise err from exc

    # --- Learn: only retriable LLMErrors sleep+retry; terminal stops immediately ---
    return call_with_retries(
        _once,
        max_attempts=max_attempts,
        on_retry=lambda attempt, exc, delay: print(
            f"retry attempt={attempt} sleep_s={delay:.3f} status={exc.status_code}",
            file=__import__("sys").stderr,
            flush=True,
        ),
    )


def complete_stream(
    messages: list[dict[str, Any]],
    *,
    settings: Settings | None = None,
    model: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    response_format: dict[str, Any] | None = None,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    on_delta: Callable[[str], None] | None = None,
    step: str = "llm.complete_stream",
) -> dict[str, Any]:
    """
    Stream a completion; return the same shape as `complete` only after commit.

    Learn:
    - Deltas go to on_delta for UX.
    - History-safe assistant_message comes from StreamAssembler.commit() only.
    - On HTTP/parse interrupt: discard assembler — never return a partial message.
    Streaming path does not auto-retry mid-stream (would corrupt assembler).
    """
    cfg = settings or load_settings()
    pinned_model = model or cfg.model
    payload = _build_payload(
        messages,
        pinned_model=pinned_model,
        temperature=temperature,
        max_tokens=max_tokens,
        response_format=response_format,
        tools=None,
        tool_choice=None,
        stream=True,
    )
    payload["stream_options"] = {"include_usage": True}

    url = f"{cfg.mammouth_base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {cfg.mammouth_api_key}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
    }

    assembler = StreamAssembler()
    timer = Timer()
    try:
        with httpx.Client(timeout=timeout_s) as client:
            with client.stream("POST", url, headers=headers, json=payload) as response:
                _raise_for_status(response)
                for chunk in _iter_sse_json(response):
                    text = assembler.ingest_chunk(chunk)
                    if text and on_delta is not None:
                        on_delta(text)
        result = assembler.commit()
        result["model"] = result.get("model") or pinned_model
        result["raw"] = {"streamed": True}
        usage = result.get("usage") or {}
        log_call(
            step=step,
            latency_ms=timer.ms(),
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            total_tokens=usage.get("total_tokens"),
            error=False,
        )
        return result
    except StreamInterrupted:
        assembler.discard()
        log_call(step=step, latency_ms=timer.ms(), error=True, detail="stream_interrupted")
        raise
    except LLMError as exc:
        assembler.discard()
        log_call(
            step=step,
            latency_ms=timer.ms(),
            error=True,
            status_code=exc.status_code,
            detail=str(exc),
        )
        raise
    except (httpx.HTTPError, json.JSONDecodeError, ValueError) as exc:
        assembler.discard()
        if isinstance(exc, httpx.TimeoutException):
            err = LLMError(f"LLM stream timed out after {timeout_s}s", retriable=True)
        elif isinstance(exc, httpx.HTTPError):
            err = LLMError(f"LLM stream transport error: {exc}", retriable=True)
        else:
            err = LLMError(f"LLM stream parse error: {exc}", retriable=False)
        log_call(step=step, latency_ms=timer.ms(), error=True, detail=str(err))
        raise err from exc


def _build_payload(
    messages: list[dict[str, Any]],
    *,
    pinned_model: str,
    temperature: float | None,
    max_tokens: int | None,
    response_format: dict[str, Any] | None,
    tools: list[dict[str, Any]] | None,
    tool_choice: str | dict[str, Any] | None,
    stream: bool,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": pinned_model,
        "messages": messages,
        "stream": stream,
    }
    if temperature is not None:
        payload["temperature"] = temperature
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    if response_format is not None:
        payload["response_format"] = response_format
    if tools is not None:
        payload["tools"] = tools
    if tool_choice is not None:
        payload["tool_choice"] = tool_choice
    return payload


def _normalize_completion(data: dict[str, Any], *, pinned_model: str) -> dict[str, Any]:
    choices = data.get("choices") or []
    if not choices:
        raise LLMError(
            f"LLM response missing choices: {data!r}",
            retriable=False,
        )

    choice = choices[0]
    message = choice.get("message") or {}
    content = _extract_content(message)
    tool_calls = message.get("tool_calls") or None
    usage = data.get("usage") or {}

    assistant_message = dict(message)
    if "role" not in assistant_message:
        assistant_message["role"] = "assistant"

    return {
        "content": content,
        "tool_calls": tool_calls,
        "assistant_message": assistant_message,
        "finish_reason": choice.get("finish_reason"),
        "model": data.get("model") or pinned_model,
        "usage": {
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "total_tokens": usage.get("total_tokens"),
        },
        "raw": data,
    }


def _iter_sse_json(response: httpx.Response) -> Iterator[dict[str, Any]]:
    """Parse text/event-stream lines into JSON objects; stop on [DONE]."""
    for line in response.iter_lines():
        if not line:
            continue
        if line.startswith(":"):
            continue
        if not line.startswith("data:"):
            continue
        data = line[len("data:") :].strip()
        if not data:
            continue
        if data == "[DONE]":
            break
        yield json.loads(data)


def _raise_for_status(response: httpx.Response) -> None:
    # --- Learn: classify via errors.py so DESIGN table matches code ---
    if response.status_code < 400:
        return
    classified = classify_http_status(
        response.status_code,
        retry_after_header=response.headers.get("Retry-After")
        or response.headers.get("retry-after"),
        body_snippet=_safe_body(response),
    )
    raise LLMError(
        classified.message,
        status_code=classified.status_code,
        retriable=classified.kind is FailureClass.RETRIABLE,
        retry_after_s=classified.retry_after_s,
    )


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
