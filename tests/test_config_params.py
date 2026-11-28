"""Step 15 — parameterized settings (TZ already covered elsewhere)."""

from __future__ import annotations

from datetime import time
from pathlib import Path

import pytest

from secretary.config import hitl_required, work_hours
from secretary.tools.calendar_write import find_free_slot


def test_work_hours_defaults(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("SECRETARY_WORK_START", raising=False)
    monkeypatch.delenv("SECRETARY_WORK_END", raising=False)
    start, end = work_hours(env_file=Path("/nonexistent.env"))
    assert start == time(9, 0)
    assert end == time(18, 0)


def test_work_hours_from_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setenv("SECRETARY_WORK_START", "10:00")
    monkeypatch.setenv("SECRETARY_WORK_END", "16:30")
    start, end = work_hours(env_file=tmp_path / "missing.env")
    assert start == time(10, 0)
    assert end == time(16, 30)


def test_work_hours_rejects_inverted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setenv("SECRETARY_WORK_START", "18:00")
    monkeypatch.setenv("SECRETARY_WORK_END", "09:00")
    with pytest.raises(RuntimeError, match="after"):
        work_hours(env_file=tmp_path / "missing.env")


def test_hitl_required_default_true(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.delenv("SECRETARY_HITL_REQUIRED", raising=False)
    assert hitl_required(env_file=tmp_path / "missing.env") is True


def test_hitl_required_false(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setenv("SECRETARY_HITL_REQUIRED", "false")
    assert hitl_required(env_file=tmp_path / "missing.env") is False


def test_find_free_slot_respects_work_hours(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("SECRETARY_WORK_START", "14:00")
    monkeypatch.setenv("SECRETARY_WORK_END", "15:00")
    # Busy day fixture has morning meetings; a 30m slot inside 14–15 should exist.
    result = find_free_slot("2026-11-25", 30)
    assert result["ok"] is True
    assert result["work_hours"] == {"start": "14:00", "end": "15:00"}
    assert result["count"] >= 1
    for slot in result["slots"]:
        assert slot["start"][11:16] >= "14:00"
        assert slot["end"][11:16] <= "15:00"
