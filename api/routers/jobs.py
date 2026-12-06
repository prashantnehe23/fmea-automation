"""
api/routers/jobs.py — B-060 (ADR-042): scans as jobs.

GET  /api/scans/{id}         — state, stage, cost and, once finished, the result
GET  /api/scans/{id}/chains.ttl — the scan's exploit chains as Turtle (B-079)
GET  /api/scans/{id}/events  — watch a job (replays what it has announced, then follows it); closing it stops nothing
POST /api/scans/{id}/cancel  — ask a job to stop; no further model call starts
POST /api/scans/{id}/resume  — run a failed or cancelled job again from the stages it finished (B-071, ADR-043)
"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse, StreamingResponse

from api import scan_body
from api.sse import stream_job
from core import budget, chain_linker, scan_jobs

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


@router.get("/api/scans/{scan_id}/chains.ttl")
def job_chains(scan_id: int, request: Request):
    """B-079: the exploit chains of a finished scan as Turtle (the `fmea:` vocabulary)."""
    chains = (_visible_job(request, scan_id).get("result") or {}).get("chains")
    if not chains or chains.get("status") not in ("ok", "partial"):
        raise HTTPException(404, "This scan has no exploit chains")
    return PlainTextResponse(chain_linker.chains_turtle(chains), media_type="text/turtle; charset=utf-8")


@router.post("/api/scans/{scan_id}/cancel")
def cancel_job(scan_id: int, request: Request):
    _visible_job(request, scan_id)
    return {"id": scan_id, "state": scan_jobs.cancel(scan_id)}


@router.post("/api/scans/{scan_id}/resume")
def resume_job(scan_id: int, request: Request):
    job = _visible_job(request, scan_id)
    if job["workspace_id"]:
        try:
            budget.day_allowance(job["workspace_id"])                  # the daily ceiling still applies (B-063)
        except budget.DailyLimitReached as exc:
            raise HTTPException(429, str(exc))
    try:
        scan_jobs.resume(scan_id, scan_body.make)
    except scan_jobs.ResumeRefused as exc:
        raise HTTPException(409, str(exc))
    except scan_jobs.QueueFull as exc:
        raise HTTPException(429, str(exc))
    return {k: v for k, v in scan_jobs.view(scan_id).items() if k != "result"}
