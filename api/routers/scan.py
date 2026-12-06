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
from api import scan_body
from api.store import build_workspace
from core import access, budget, scan_jobs
from core.llm_errors import scan_error_event
from core.predict import confirmation_detail, confirmed, predict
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
    prediction = predict([len(req.code.encode())], db.upsert_workspace(ws) if ws else None, req.max_spend_usd)
    if not confirmed(prediction, req.confirmed_estimate_usd):          # B-097: the person sees the estimate and confirms before anything is spent
        raise HTTPException(status_code=409, detail=confirmation_detail(prediction))

    spec = scan_body.spec_for(req, ws)
    body = scan_body.make("scan", req.code, spec, run_fmea)

    try:
        handle = scan_jobs.submit("scan", body, workspace_id=db.upsert_workspace(ws, created_by=request.state.user.get("id")) if ws else None,
                                  owner_id=(getattr(request.state, "user", None) or {}).get("id"),
                                  source=req.code, workspace=req.workspace.model_dump() if req.workspace else None, spec=spec,
                                  estimate_usd=prediction["raw_usd"])
    except scan_jobs.QueueFull as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    return StreamingResponse(stream_job(handle.job_id), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/api/scan/estimate")
async def estimate(req: ScanRequest, request: Request):
    """B-097: what this scan is expected to cost, whether it must be confirmed, and the ceiling that will apply. Starts nothing."""
    ws = build_workspace(req.workspace) if req.workspace else None
    if ws is not None:
        access.check_workspace_names(request.state.user, ws.customer, ws.project, "write")
    return predict([len(req.code.encode())], db.find_workspace_id(ws.customer, ws.project) if ws else None, req.max_spend_usd)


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
