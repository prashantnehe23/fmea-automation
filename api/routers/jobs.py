"""
api/routers/jobs.py — B-060 (ADR-042): scans as jobs.

GET  /api/scans/{id}         — state, stage, cost and, once finished, the result
GET  /api/scans/{id}/events  — watch a job (replays what it has announced, then follows it); closing it stops nothing
POST /api/scans/{id}/cancel  — ask a job to stop; no further model call starts
"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from api.sse import stream_job
from core import scan_jobs

router = APIRouter(tags=["jobs"])


def _visible_job(request: Request, scan_id: int, need: str = "read") -> dict:
    job = scan_jobs.view(scan_id)
    if job is None or not scan_jobs.can_view_job(getattr(request.state, "user", None), job):
        raise HTTPException(404, "Scan not found")
    return job


@router.get("/api/scans/{scan_id}")
def get_job(scan_id: int, request: Request):
    return _visible_job(request, scan_id)


@router.get("/api/scans/{scan_id}/events")
async def job_events(scan_id: int, request: Request):
    _visible_job(request, scan_id)
    return StreamingResponse(stream_job(scan_id, {"stage": "attached", "job_id": scan_id}), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/api/scans/{scan_id}/cancel")
def cancel_job(scan_id: int, request: Request):
    _visible_job(request, scan_id)
    return {"id": scan_id, "state": scan_jobs.cancel(scan_id)}
