"""Load mock calendar/task fixture stores."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from secretary.config import project_root


def fixtures_dir() -> Path:
    return project_root() / "fixtures"


@lru_cache(maxsize=4)
def load_calendar(path: str | None = None) -> dict[str, Any]:
    p = Path(path) if path else fixtures_dir() / "calendar.json"
    return json.loads(p.read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def load_tasks(path: str | None = None) -> dict[str, Any]:
    p = Path(path) if path else fixtures_dir() / "tasks.json"
    return json.loads(p.read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def load_emails(path: str | None = None) -> dict[str, Any]:
    p = Path(path) if path else fixtures_dir() / "emails.json"
    return json.loads(p.read_text(encoding="utf-8"))


def clear_store_cache() -> None:
    load_calendar.cache_clear()
    load_tasks.cache_clear()
    load_emails.cache_clear()
