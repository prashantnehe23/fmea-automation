"""
api/sse.py — Server-Sent Events helpers.

Each SSE frame is:
    event: <name>\n
    data: <json>\n
    \n
"""

import json
from typing import Any


def sse_event(data: Any, event: str = "message") -> str:
    """Serialise *data* to a single SSE frame string."""
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


async def stream_job(job_id: int, first: dict | None = None):
    """B-060: an SSE stream that only watches a scan job. Closing it stops nothing; opening it again replays the job's progress."""
    import asyncio

    from core import scan_jobs
    yield sse_event(first or {"stage": "init", "msg": "FMEA pipeline started", "job_id": job_id})
    for payload, event in scan_jobs.stream_events(job_id):
        if payload is None:
            await asyncio.sleep(0.2)
            continue
        yield sse_event(payload, event=event or "message")
