"""Request / response shapes for the console API (no secrets)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class AgendaRequest(BaseModel):
    date: str = Field(..., examples=["2026-11-25"])
    mode: Literal["workflow", "agent"] = "workflow"
    timezone: str | None = None


class MailRequest(BaseModel):
    limit: int = Field(5, ge=1, le=50)
    mode: Literal["workflow", "agent"] = "workflow"
    email_ids: list[str] | None = None


class RemindRequest(BaseModel):
    date: str = Field(..., examples=["2026-11-25"])
    timezone: str | None = None


class ProposeRequest(BaseModel):
    request: str
    date: str
    duration_minutes: int = Field(30, ge=15, le=240)
    approve: bool = False
    timezone: str | None = None


class OrganizeRequest(BaseModel):
    date: str
    request: str | None = None
    approve: bool = False
    timezone: str | None = None


class JobResponse(BaseModel):
    ok: bool = True
    result: dict[str, Any]
