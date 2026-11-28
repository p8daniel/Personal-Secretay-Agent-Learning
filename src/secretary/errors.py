"""Retriable vs terminal failure handling — Step 12 / Phase J."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, TypeVar

# --- Learn: cap retries — never hammer terminal failures ---
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_BASE_BACKOFF_S = 0.5
DEFAULT_MAX_BACKOFF_S = 8.0

T = TypeVar("T")


class FailureClass(str, Enum):
    RETRIABLE = "retriable"
    TERMINAL = "terminal"
    NOT_AN_ERROR = "not_an_error"


@dataclass(frozen=True)
class ClassifiedFailure:
    kind: FailureClass
    message: str
    status_code: int | None = None
    retry_after_s: float | None = None


class LLMError(RuntimeError):
    """LLM/API failure with classification metadata."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retriable: bool = False,
        retry_after_s: float | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        # --- Learn: retriable flag drives backoff; terminal never loops ---
        self.retriable = retriable
        self.retry_after_s = retry_after_s


def classify_http_status(
    status_code: int,
    *,
    retry_after_header: str | None = None,
    body_snippet: str = "",
) -> ClassifiedFailure:
    """
    Map HTTP-like statuses to DESIGN §2 failure table.

    Learn:
    - 429 / 529 / 5xx → RETRIABLE (honor Retry-After when present)
    - 400 / 401 / 403 → TERMINAL (do not retry same payload)
    """
    retry_after = parse_retry_after(retry_after_header)

    if status_code in {429, 529}:
        return ClassifiedFailure(
            kind=FailureClass.RETRIABLE,
            status_code=status_code,
            message=(
                f"LLM rate-limited or overloaded ({status_code}); "
                "retry with backoff"
                + (f" (retry-after={retry_after}s)" if retry_after else "")
            ),
            retry_after_s=retry_after,
        )
    if status_code >= 500:
        return ClassifiedFailure(
            kind=FailureClass.RETRIABLE,
            status_code=status_code,
            message=f"LLM server error ({status_code}): {body_snippet or '<empty>'}",
            retry_after_s=retry_after,
        )
    if status_code in {401, 403}:
        return ClassifiedFailure(
            kind=FailureClass.TERMINAL,
            status_code=status_code,
            message=(
                f"LLM auth failed ({status_code}). Check MAMMOUTH_API_KEY."
            ),
        )
    if status_code == 400:
        return ClassifiedFailure(
            kind=FailureClass.TERMINAL,
            status_code=status_code,
            message=f"LLM bad request (400): {body_snippet or '<empty>'}",
        )
    if status_code >= 400:
        return ClassifiedFailure(
            kind=FailureClass.TERMINAL,
            status_code=status_code,
            message=f"LLM error ({status_code}): {body_snippet or '<empty>'}",
        )
    return ClassifiedFailure(
        kind=FailureClass.NOT_AN_ERROR,
        status_code=status_code,
        message="ok",
    )


def parse_retry_after(value: str | None) -> float | None:
    """Parse Retry-After as seconds (integer or float). Ignore HTTP-date form for v1."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        seconds = float(text)
    except ValueError:
        return None
    if seconds < 0:
        return None
    return seconds


def backoff_seconds(
    attempt: int,
    *,
    base_s: float = DEFAULT_BASE_BACKOFF_S,
    max_s: float = DEFAULT_MAX_BACKOFF_S,
    retry_after_s: float | None = None,
    jitter: bool = True,
) -> float:
    """
    Exponential backoff with cap; Retry-After wins when larger.

    attempt is 1-based (first retry after failure = attempt 1).
    """
    # --- Learn: honor provider Retry-After; otherwise 0.5, 1, 2… capped ---
    expo = min(max_s, base_s * (2 ** max(0, attempt - 1)))
    if retry_after_s is not None:
        expo = max(expo, float(retry_after_s))
    if jitter:
        expo = expo * (0.8 + 0.4 * random.random())
    return min(max_s * 2, expo)


def call_with_retries(
    fn: Callable[[], T],
    *,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    sleep: Callable[[float], None] = time.sleep,
    on_retry: Callable[[int, LLMError, float], None] | None = None,
) -> T:
    """
    Run fn; retry only when LLMError.retriable is True.

    Learn: terminal errors raise immediately — retries must not hammer them.
    """
    last_exc: LLMError | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except LLMError as exc:
            last_exc = exc
            # --- Learn: terminal → stop; retriable → backoff then retry ---
            if not exc.retriable or attempt >= max_attempts:
                raise
            delay = backoff_seconds(
                attempt,
                retry_after_s=exc.retry_after_s,
            )
            if on_retry is not None:
                on_retry(attempt, exc, delay)
            sleep(delay)
    assert last_exc is not None
    raise last_exc


def tool_error_result(
    name: str,
    message: str,
    *,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Standard tool failure payload for the agent loop.

    Learn: is_error=true tells the model the tool failed (Phase J) —
    do not HTTP-retry these by default; let the model adapt or stop.
    """
    out: dict[str, Any] = {
        "ok": False,
        "is_error": True,
        "tool": name,
        "error": message,
    }
    if extra:
        out.update(extra)
    return out
