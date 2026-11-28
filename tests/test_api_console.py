"""Console API tests (FastAPI TestClient) — no live LLM required."""

from __future__ import annotations

from unittest.mock import patch

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from secretary.api.app import create_app
from secretary.metrics import STORE, log_call


@pytest.fixture
def client():
    STORE.clear()
    return TestClient(create_app())


def test_health_shape(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert "hitl_required" in data or data.get("ok") is False
    assert "prompt_version" in data or "error" in data
    # Never leak secrets
    blob = res.text.lower()
    assert "mammouth_api_key" not in blob
    assert "sk-" not in blob


def test_metrics_and_clear(client: TestClient):
    log_call(step="test.step", latency_ms=12.5, total_tokens=10, error=False)
    res = client.get("/api/metrics")
    assert res.status_code == 200
    body = res.json()
    assert body["summary"]["calls"] >= 1
    assert isinstance(body["recent"], list)
    cleared = client.post("/api/metrics/clear")
    assert cleared.status_code == 200
    assert cleared.json()["summary"]["calls"] == 0


def test_audit_and_memory(client: TestClient):
    assert client.get("/api/audit").status_code == 200
    mem = client.get("/api/memory")
    assert mem.status_code == 200
    assert "dismissed_reminder_task_ids" in mem.json()


def test_propose_without_approve_does_not_apply(client: TestClient):
    fake = {
        "proposal": {
            "intent": "schedule",
            "summary": "Meet Alex",
            "needs_confirmation": True,
            "actions": [],
        },
        "apply_result": None,
        "note": "Proposal only",
    }
    with patch(
        "secretary.api.routes_jobs.propose_calendar_change",
        return_value=fake,
    ) as mocked:
        res = client.post(
            "/api/propose",
            json={
                "request": "30 min with Alex",
                "date": "2026-12-01",
                "approve": False,
            },
        )
    assert res.status_code == 200
    assert res.json()["result"]["apply_result"] is None
    kwargs = mocked.call_args.kwargs
    assert kwargs["apply"] is False
    assert kwargs["approve_all"] is False


def test_propose_approve_passes_hitl_flags(client: TestClient):
    fake = {
        "proposal": {"needs_confirmation": True, "actions": []},
        "apply_result": {"applied": [], "skipped": []},
    }
    with patch(
        "secretary.api.routes_jobs.propose_calendar_change",
        return_value=fake,
    ) as mocked:
        res = client.post(
            "/api/propose",
            json={
                "request": "30 min with Alex",
                "date": "2026-12-01",
                "approve": True,
            },
        )
    assert res.status_code == 200
    kwargs = mocked.call_args.kwargs
    assert kwargs["apply"] is True
    assert kwargs["approve_all"] is True


def test_metrics_stream_sse(client: TestClient):
    with client.stream("GET", "/api/metrics/stream") as res:
        assert res.status_code == 200
        assert "text/event-stream" in res.headers.get("content-type", "")
        # Read first chunk then stop
        line = next(res.iter_lines())
        assert line.startswith("data: ") or line == ""
