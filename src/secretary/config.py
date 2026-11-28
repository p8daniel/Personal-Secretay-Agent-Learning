"""Load app settings from environment (and optional `.env`)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import time
from pathlib import Path

from dotenv import load_dotenv

# agent_demo/ root (…/agent_demo/src/secretary/config.py → parents[2])
_PROJECT_ROOT = Path(__file__).resolve().parents[2]

# --- Learn (Step 15): pin prompt bundle so promote/rollback is explicit ---
PROMPT_VERSION = "2026-11-28.v1"

_HHMM_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def _parse_hhmm(raw: str, *, default: time, label: str) -> time:
    text = (raw or "").strip()
    if not text:
        return default
    match = _HHMM_RE.match(text)
    if not match:
        raise RuntimeError(
            f"{label} must be HH:MM (24h), got {raw!r}. Example: 09:00"
        )
    return time(int(match.group(1)), int(match.group(2)))


def _env_bool(name: str, default: bool) -> bool:
    raw = (os.getenv(name) or "").strip().lower()
    if not raw:
        return default
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError(f"{name} must be true/false, got {raw!r}")


@dataclass(frozen=True)
class Settings:
    mammouth_api_key: str
    mammouth_base_url: str
    model: str
    rollback_model: str
    timezone: str
    language: str
    data_backend: str
    work_start: time
    work_end: time
    hitl_required: bool
    prompt_version: str


def load_settings(*, env_file: Path | None = None) -> Settings:
    """Load settings. Missing API key raises clearly (terminal auth failure)."""
    load_dotenv(env_file or (_PROJECT_ROOT / ".env"))

    api_key = (os.getenv("MAMMOUTH_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError(
            "MAMMOUTH_API_KEY is missing. Copy .env.example to .env and set your key."
        )

    base_url = (os.getenv("MAMMOUTH_BASE_URL") or "https://api.mammouth.ai/v1").rstrip("/")
    # --- Learn: pin model id; keep prior id for rollback ---
    model = (os.getenv("SECRETARY_MODEL") or "claude-sonnet-5-5").strip()
    rollback_model = (
        os.getenv("SECRETARY_ROLLBACK_MODEL") or "claude-sonnet-5-5"
    ).strip()

    work_start = _parse_hhmm(
        os.getenv("SECRETARY_WORK_START") or "09:00",
        default=time(9, 0),
        label="SECRETARY_WORK_START",
    )
    work_end = _parse_hhmm(
        os.getenv("SECRETARY_WORK_END") or "18:00",
        default=time(18, 0),
        label="SECRETARY_WORK_END",
    )
    if work_end <= work_start:
        raise RuntimeError(
            "SECRETARY_WORK_END must be after SECRETARY_WORK_START "
            f"(got {work_start.strftime('%H:%M')}–{work_end.strftime('%H:%M')})"
        )

    return Settings(
        mammouth_api_key=api_key,
        mammouth_base_url=base_url,
        model=model,
        rollback_model=rollback_model,
        timezone=(os.getenv("SECRETARY_TZ") or "Europe/Paris").strip(),
        language=(os.getenv("SECRETARY_LANG") or "fr").strip(),
        data_backend=(os.getenv("SECRETARY_DATA") or "fixtures").strip(),
        work_start=work_start,
        work_end=work_end,
        # Default true: writes need --approve / --approve-id / --interactive.
        hitl_required=_env_bool("SECRETARY_HITL_REQUIRED", True),
        prompt_version=(os.getenv("SECRETARY_PROMPT_VERSION") or PROMPT_VERSION).strip(),
    )


def project_root() -> Path:
    return _PROJECT_ROOT


def work_hours(*, env_file: Path | None = None) -> tuple[time, time]:
    """
    Work-hour window for free-slot / organize.

    Prefer load_settings when API key is available; fall back to env-only parse
    so tools/tests can run without a key.
    """
    load_dotenv(env_file or (_PROJECT_ROOT / ".env"))
    start = _parse_hhmm(
        os.getenv("SECRETARY_WORK_START") or "09:00",
        default=time(9, 0),
        label="SECRETARY_WORK_START",
    )
    end = _parse_hhmm(
        os.getenv("SECRETARY_WORK_END") or "18:00",
        default=time(18, 0),
        label="SECRETARY_WORK_END",
    )
    if end <= start:
        raise RuntimeError(
            "SECRETARY_WORK_END must be after SECRETARY_WORK_START "
            f"(got {start.strftime('%H:%M')}–{end.strftime('%H:%M')})"
        )
    return start, end


def hitl_required(*, env_file: Path | None = None) -> bool:
    load_dotenv(env_file or (_PROJECT_ROOT / ".env"))
    return _env_bool("SECRETARY_HITL_REQUIRED", True)
