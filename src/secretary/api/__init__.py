"""Local console API (FastAPI) — thin wrapper over loop / metrics / data."""

from secretary.api.app import create_app

__all__ = ["create_app"]
