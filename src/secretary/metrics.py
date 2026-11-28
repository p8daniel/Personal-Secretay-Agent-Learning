"""Per-call token / latency / error instrumentation — Step 12."""

from __future__ import annotations

import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Any, TextIO


@dataclass
class CallRecord:
    step: str
    latency_ms: float
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    error: bool
    status_code: int | None = None
    detail: str = ""


@dataclass
class MetricsStore:
    """In-process counters for tests / simple dashboards."""

    calls: list[CallRecord] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def add(self, record: CallRecord) -> None:
        with self._lock:
            self.calls.append(record)

    def clear(self) -> None:
        with self._lock:
            self.calls.clear()

    def error_rate(self) -> float:
        with self._lock:
            if not self.calls:
                return 0.0
            errors = sum(1 for c in self.calls if c.error)
            return errors / len(self.calls)

    def summary(self) -> dict[str, Any]:
        with self._lock:
            n = len(self.calls)
            errors = sum(1 for c in self.calls if c.error)
            latencies = [c.latency_ms for c in self.calls]
            tokens = [c.total_tokens or 0 for c in self.calls]
            return {
                "calls": n,
                "errors": errors,
                "error_rate": (errors / n) if n else 0.0,
                "avg_latency_ms": round(sum(latencies) / n, 2) if n else 0.0,
                "total_tokens": sum(tokens),
            }

    def recent(self, limit: int = 50) -> list[CallRecord]:
        with self._lock:
            return list(self.calls[-limit:])


# Process-wide store (tests can clear).
STORE = MetricsStore()


def log_call(
    *,
    step: str,
    latency_ms: float,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    total_tokens: int | None = None,
    error: bool = False,
    status_code: int | None = None,
    detail: str = "",
    file: TextIO | None = None,
    store: MetricsStore | None = None,
) -> CallRecord:
    """
    One dashboard/log line per call with the three core metrics.

    Learn: tokens + latency + error — enough to watch cost and reliability.
    Format is stable for grepping: `metrics step=... latency_ms=... ...`
    """
    record = CallRecord(
        step=step,
        latency_ms=round(latency_ms, 2),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        error=error,
        status_code=status_code,
        detail=detail,
    )
    (store or STORE).add(record)

    # --- Learn: single structured stderr line (no secrets) ---
    out = file or sys.stderr
    parts = [
        "metrics",
        f"step={step}",
        f"latency_ms={record.latency_ms}",
        f"prompt_tokens={prompt_tokens if prompt_tokens is not None else '-'}",
        f"completion_tokens={completion_tokens if completion_tokens is not None else '-'}",
        f"total_tokens={total_tokens if total_tokens is not None else '-'}",
        f"error={1 if error else 0}",
    ]
    if status_code is not None:
        parts.append(f"status={status_code}")
    if detail:
        # Keep detail short — never log API keys / bodies with secrets.
        safe = detail.replace("\n", " ")[:120]
        parts.append(f"detail={safe!r}")
    print(" ".join(parts), file=out, flush=True)
    return record


class Timer:
    """Simple wall-clock timer for a single call."""

    def __init__(self) -> None:
        self._start = time.perf_counter()

    def ms(self) -> float:
        return (time.perf_counter() - self._start) * 1000.0
