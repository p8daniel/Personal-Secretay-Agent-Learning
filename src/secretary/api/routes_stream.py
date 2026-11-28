"""SSE metrics stream for the console monitor panel."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from secretary.api.routes_monitor import metrics_payload

router = APIRouter(tags=["stream"])


@router.get("/metrics/stream")
async def metrics_stream() -> StreamingResponse:
    async def event_gen():
        while True:
            payload = metrics_payload(limit=40)
            yield f"data: {json.dumps(payload)}\n\n"
            await asyncio.sleep(1.0)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
