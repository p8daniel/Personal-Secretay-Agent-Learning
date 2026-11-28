"""Failure classification, retries, is_error, metrics (Step 12)."""

from __future__ import annotations

import io

import pytest

from secretary.client import (
    OnceRateLimitSimulator,
    complete,
    set_rate_limit_simulator,
)
from secretary.errors import (
    FailureClass,
    LLMError,
    backoff_seconds,
    call_with_retries,
    classify_http_status,
    parse_retry_after,
    tool_error_result,
)
from secretary.metrics import STORE, log_call
from secretary.tools.registry import execute_tool


@pytest.fixture(autouse=True)
def _clean_metrics_and_sim():
    STORE.clear()
    set_rate_limit_simulator(None)
    yield
    set_rate_limit_simulator(None)
    STORE.clear()


def test_classify_429_retriable_honors_retry_after():
    c = classify_http_status(429, retry_after_header="2")
    assert c.kind is FailureClass.RETRIABLE
    assert c.retry_after_s == 2.0


def test_classify_401_terminal():
    c = classify_http_status(401)
    assert c.kind is FailureClass.TERMINAL


def test_classify_500_retriable():
    c = classify_http_status(500, body_snippet="boom")
    assert c.kind is FailureClass.RETRIABLE


def test_terminal_errors_are_not_retried():
    calls = {"n": 0}

    def boom() -> None:
        calls["n"] += 1
        raise LLMError("bad key", status_code=401, retriable=False)

    with pytest.raises(LLMError) as excinfo:
        call_with_retries(boom, max_attempts=3, sleep=lambda _s: None)
    assert excinfo.value.status_code == 401
    # --- Learn: terminal → single attempt only ---
    assert calls["n"] == 1


def test_retriable_errors_backoff_then_succeed():
    calls = {"n": 0}
    sleeps: list[float] = []

    def flaky() -> str:
        calls["n"] += 1
        if calls["n"] < 3:
            raise LLMError("busy", status_code=429, retriable=True, retry_after_s=0.01)
        return "ok"

    out = call_with_retries(
        flaky,
        max_attempts=3,
        sleep=lambda s: sleeps.append(s),
    )
    assert out == "ok"
    assert calls["n"] == 3
    assert len(sleeps) == 2
    assert all(s >= 0.01 for s in sleeps)


def test_backoff_prefers_retry_after():
    delay = backoff_seconds(1, retry_after_s=3.0, jitter=False, base_s=0.5, max_s=8.0)
    assert delay == 3.0


def test_parse_retry_after():
    assert parse_retry_after("1.5") == 1.5
    assert parse_retry_after("nope") is None


def test_tool_error_result_sets_is_error():
    r = tool_error_result("list_events", "bad date")
    assert r["ok"] is False
    assert r["is_error"] is True


def test_execute_tool_failure_has_is_error():
    result = execute_tool("list_events", {"date": "not-a-date"})
    assert result["ok"] is False
    assert result["is_error"] is True
    assert "error" in result


def test_execute_tool_success_is_error_false():
    result = execute_tool("list_events", {"date": "2026-12-31"})
    assert result["ok"] is True
    assert result["is_error"] is False


def test_metrics_log_line_format():
    buf = io.StringIO()
    log_call(
        step="llm.complete",
        latency_ms=12.3,
        prompt_tokens=10,
        completion_tokens=5,
        total_tokens=15,
        error=False,
        file=buf,
    )
    line = buf.getvalue()
    assert "metrics step=llm.complete" in line
    assert "latency_ms=12.3" in line
    assert "prompt_tokens=10" in line
    assert "completion_tokens=5" in line
    assert "error=0" in line
    assert STORE.summary()["calls"] == 1
    assert STORE.error_rate() == 0.0


def test_once_rate_limit_simulator_recovers(monkeypatch):
    """Prove recovery: first call 429 (simulated), second succeeds without real HTTP."""
    sim = OnceRateLimitSimulator(fail_times=1, retry_after_s=0.0)
    set_rate_limit_simulator(sim)

    # Stub httpx so the successful attempt does not hit the network.
    class _FakeResponse:
        status_code = 200
        headers: dict[str, str] = {}

        @staticmethod
        def json() -> dict:
            return {
                "choices": [
                    {
                        "message": {"role": "assistant", "content": '{"ok":true}'},
                        "finish_reason": "stop",
                    }
                ],
                "model": "fake",
                "usage": {
                    "prompt_tokens": 1,
                    "completion_tokens": 1,
                    "total_tokens": 2,
                },
            }

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return _FakeResponse()

    monkeypatch.setattr("secretary.client.httpx.Client", _FakeClient)
    monkeypatch.setattr(
        "secretary.client.load_settings",
        lambda: type(
            "S",
            (),
            {
                "mammouth_api_key": "test",
                "mammouth_base_url": "https://example.test/v1",
                "model": "fake",
            },
        )(),
    )

    result = complete(
        [{"role": "user", "content": "hi"}],
        max_attempts=3,
        step="test.rate_limit",
    )
    assert result["content"] == '{"ok":true}'
    assert sim.calls == 2  # 1 simulated fail + 1 real(fake) success
    # Metrics: one error line + one success line
    assert STORE.summary()["errors"] >= 1
    assert STORE.summary()["calls"] >= 2
