"""Load app settings from environment (and optional `.env`)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# agent_demo/ root (…/agent_demo/src/secretary/config.py → parents[2])
_PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    mammouth_api_key: str
    mammouth_base_url: str
    model: str
    timezone: str
    language: str
    data_backend: str


def load_settings(*, env_file: Path | None = None) -> Settings:
    """Load settings. Missing API key raises clearly (terminal auth failure)."""
    load_dotenv(env_file or (_PROJECT_ROOT / ".env"))

    api_key = (os.getenv("MAMMOUTH_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError(
            "MAMMOUTH_API_KEY is missing. Copy .env.example to .env and set your key."
        )

    base_url = (os.getenv("MAMMOUTH_BASE_URL") or "https://api.mammouth.ai/v1").rstrip("/")
    model = (os.getenv("SECRETARY_MODEL") or "claude-sonnet-5-5").strip()

    return Settings(
        mammouth_api_key=api_key,
        mammouth_base_url=base_url,
        model=model,
        timezone=(os.getenv("SECRETARY_TZ") or "Europe/Paris").strip(),
        language=(os.getenv("SECRETARY_LANG") or "fr").strip(),
        data_backend=(os.getenv("SECRETARY_DATA") or "fixtures").strip(),
    )


def project_root() -> Path:
    return _PROJECT_ROOT
