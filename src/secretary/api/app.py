"""FastAPI app for the local secretary console."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from secretary.api.routes_jobs import router as jobs_router
from secretary.api.routes_monitor import router as monitor_router
from secretary.api.routes_stream import router as stream_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Secretary console API",
        description="Thin local API over the personal secretary agent (fixtures + HITL).",
        version="0.1.0",
    )
    # Vite default + common localhost variants — bind API to 127.0.0.1 only in __main__.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(monitor_router, prefix="/api")
    app.include_router(jobs_router, prefix="/api")
    app.include_router(stream_router, prefix="/api")
    return app


app = create_app()
