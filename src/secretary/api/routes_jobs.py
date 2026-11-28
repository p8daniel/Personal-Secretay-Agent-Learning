"""Job endpoints — thin wrappers over loop.py. Writes default to proposal-only."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from secretary.api.schemas import (
    AgendaRequest,
    JobResponse,
    MailRequest,
    OrganizeRequest,
    ProposeRequest,
    RemindRequest,
)
from secretary.loop import (
    LoopError,
    generate_agenda_for_date,
    generate_reminders_for_date,
    propose_calendar_change,
    summarize_mailbox,
)

router = APIRouter(tags=["jobs"])


def _run(fn) -> dict[str, Any]:
    try:
        return fn()
    except LoopError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/agenda", response_model=JobResponse)
def agenda(body: AgendaRequest) -> JobResponse:
    result = _run(
        lambda: generate_agenda_for_date(
            body.date,
            mode=body.mode,
            timezone=body.timezone,
        )
    )
    return JobResponse(result=result)


@router.post("/mail", response_model=JobResponse)
def mail(body: MailRequest) -> JobResponse:
    result = _run(
        lambda: summarize_mailbox(
            limit=body.limit,
            email_ids=body.email_ids,
            mode=body.mode,
        )
    )
    return JobResponse(result=result)


@router.post("/remind", response_model=JobResponse)
def remind(body: RemindRequest) -> JobResponse:
    result = _run(
        lambda: generate_reminders_for_date(
            body.date,
            timezone=body.timezone,
        )
    )
    return JobResponse(result=result)


@router.post("/propose", response_model=JobResponse)
def propose(body: ProposeRequest) -> JobResponse:
    # --- Learn: approve=false by default — UI must confirm then re-POST ---
    result = _run(
        lambda: propose_calendar_change(
            intent="schedule",
            user_request=body.request,
            date=body.date,
            duration_minutes=body.duration_minutes,
            timezone=body.timezone,
            apply=body.approve,
            approve_all=body.approve,
            interactive=False,
        )
    )
    return JobResponse(result=result)


@router.post("/organize", response_model=JobResponse)
def organize(body: OrganizeRequest) -> JobResponse:
    user_request = body.request or (
        f"Propose a light reorganization of the calendar for {body.date}."
    )
    result = _run(
        lambda: propose_calendar_change(
            intent="organize",
            user_request=user_request,
            date=body.date,
            timezone=body.timezone,
            apply=body.approve,
            approve_all=body.approve,
            interactive=False,
        )
    )
    return JobResponse(result=result)
