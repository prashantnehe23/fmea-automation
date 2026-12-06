"""
api/routers/scan.py

POST /api/scan    — submit code for FMEA analysis; returns SSE stream of
                    stage progress events, then a final "complete" event with
                    the full serialised result.
GET  /api/scan/{scan_id} — the stored result of a finished scan (kept for one release; see api/routers/jobs.py for /api/scans/{id}).
"""

from __future__ import annotations

import memory.db as db
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from api.schemas import ScanRequest
from api.sse import sse_event, stream_job
from api.store import build_workspace, finish_scan_result
from core import access, budget, scan_jobs
from core.llm_errors import scan_error_event
from workflows.fmea_pipeline import run_fmea

router = APIRouter()


@router.post("/api/scan")
async def submit_scan(req: ScanRequest, request: Request):
    """
    Queue an FMEA scan on pasted code and stream its progress via Server-Sent Events (B-060: the scan is a job; closing the
    stream does not stop it, and GET /api/scans/{id}/events watches it again).

    Event shapes:
      {"stage": "init",       "msg": "...", "job_id": N}
      {"stage": "surveyor",   "status": "running"}  … etc
      {"stage": "complete",   "scan_id": N, "result": {...}}
      {"stage": "error",      "msg": "..."}   (event: error)
    """
    ws = build_workspace(req.workspace) if req.workspace else None
    if ws is not None:                                    # B-064: only a member who may scan can scan into a project
        access.check_workspace_names(request.state.user, ws.customer, ws.project, "write")
    refused = _refused(ws)
    if refused:
        return _sse_error(refused)

    def body(job_id, on_progress):
        result = budget.run_scan(req.max_spend_usd, ws, run_fmea,
                                 req.code,
                                 max_failure_modes=req.max_failure_modes,
                                 force_rerun=req.force_rerun,
                                 workspace=ws,
                                 on_progress=on_progress,
                                 discovery=req.discovery)
        return finish_scan_result(result, req.code), None

    try:
        handle = scan_jobs.submit("scan", body, workspace_id=db.upsert_workspace(ws, created_by=request.state.user.get("id")) if ws else None,
                                  owner_id=(getattr(request.state, "user", None) or {}).get("id"),
                                  source=req.code, workspace=req.workspace.model_dump() if req.workspace else None)
    except scan_jobs.QueueFull as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    return StreamingResponse(stream_job(handle.job_id), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def _refused(ws) -> dict | None:
    """The project's daily spend ceiling is checked before a job exists: a refused scan is no job at all (B-063)."""
    if ws is None:
        return None
    try:
        budget.day_allowance(db.upsert_workspace(ws))
    except budget.DailyLimitReached as exc:
        return scan_error_event(exc)
    return None


def _sse_error(payload: dict) -> StreamingResponse:
    return StreamingResponse(iter([sse_event(payload, event="error")]), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/api/scan/{scan_id}")
async def get_scan(scan_id: int):
    """Alias kept for one release (B-060): the result of a finished scan job."""
    job = scan_jobs.view(scan_id)
    if job is None or job["state"] != "completed":
        raise HTTPException(status_code=404, detail="Scan not found")
    return job["result"]
