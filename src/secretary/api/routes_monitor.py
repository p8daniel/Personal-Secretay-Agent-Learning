"""Health, metrics, audit log, memory — monitoring surfaces for the console."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query

from secretary.config import PROMPT_VERSION, hitl_required, load_settings, project_root
from secretary.memory import load_memory
from secretary.metrics import STORE

router = APIRouter(tags=["monitor"])


def _audit_path() -> Path:
    return project_root() / "data" / "audit.log"


def metrics_payload(*, limit: int = 50) -> dict[str, Any]:
    return {
        "summary": STORE.summary(),
        "recent": [asdict(r) for r in STORE.recent(limit)],
    }


@router.get("/health")
def health() -> dict[str, Any]:
    """Public status — never includes API keys."""
    try:
        cfg = load_settings()
        return {
            "ok": True,
            "model": cfg.model,
            "rollback_model": cfg.rollback_model,
            "prompt_version": cfg.prompt_version,
            "timezone": cfg.timezone,
            "language": cfg.language,
            "data_backend": cfg.data_backend,
            "hitl_required": cfg.hitl_required,
            "work_hours": {
                "start": cfg.work_start.strftime("%H:%M"),
                "end": cfg.work_end.strftime("%H:%M"),
            },
        }
    except RuntimeError as exc:
        # Missing key still returns useful non-secret status for the UI.
        return {
            "ok": False,
            "error": str(exc),
            "prompt_version": PROMPT_VERSION,
            "hitl_required": hitl_required(),
        }


@router.get("/metrics")
def get_metrics(limit: int = Query(50, ge=1, le=500)) -> dict[str, Any]:
    return metrics_payload(limit=limit)


@router.post("/metrics/clear")
def clear_metrics() -> dict[str, Any]:
    STORE.clear()
    return {"ok": True, "summary": STORE.summary()}


@router.get("/audit")
def get_audit(limit: int = Query(100, ge=1, le=1000)) -> dict[str, Any]:
    path = _audit_path()
    if not path.exists():
        return {"ok": True, "path": "data/audit.log", "lines": []}
    raw_lines = path.read_text(encoding="utf-8").splitlines()
    tail = raw_lines[-limit:]
    parsed: list[Any] = []
    for line in tail:
        line = line.strip()
        if not line:
            continue
        try:
            parsed.append(json.loads(line))
        except json.JSONDecodeError:
            parsed.append({"raw": line})
    return {"ok": True, "path": "data/audit.log", "lines": parsed}


@router.get("/memory")
def get_memory() -> dict[str, Any]:
    mem = load_memory()
    return {
        "ok": True,
        "dismissed_reminder_task_ids": mem.get("dismissed_reminder_task_ids") or [],
        "updated_at": mem.get("updated_at"),
    }
