"""
api/routers/jobs.py — B-060 (ADR-042): scans as jobs.

GET  /api/scans/{id}         — state, stage, cost and, once finished, the result
GET  /api/scans/{id}/chains.ttl — the scan's exploit chains as Turtle (B-079)
GET  /api/projects/{id}/scans/active — a project's queued and running scans, and its latest one if it failed or was cancelled (B-095)
GET  /api/scans/{id}/events  — watch a job (replays what it has announced, then follows it); closing it stops nothing
POST /api/scans/{id}/cancel  — ask a job to stop; no further model call starts
POST /api/scans/{id}/resume  — run a failed or cancelled job again from the stages it finished (B-071, ADR-043)
POST /api/scans/{id}/continue — carry on a scan the spend ceiling stopped, within what is left of the ceiling (B-097, ADR-044)
GET  /api/projects/{id}/usage — today's spend against the day ceiling, and the running scan against the scan ceiling (B-097)
GET  /api/scans/{id}/trace    — the agent decision trace of a scan: one span per stage and the events (B-098, ADR-045)
GET  /api/workspace/{id}/findings/{finding_id}/chain — what the scans and people did to one finding, in order (B-098)
"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse, StreamingResponse

from api import scan_body
from api.sse import stream_job
import memory.db as db
from core import budget, chain_linker, scan_jobs
from memory import scan_jobs as job_store
from memory import spend_log
from memory import trace_store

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


@router.post("/api/scans/{scan_id}/continue")
def continue_job(scan_id: int, request: Request):
    job = _visible_job(request, scan_id)
    left = budget.default_ceiling("scan") - float(job["cost_usd"] or 0)         # the ceiling is per scan: what it already spent counts
    if left <= 0:
        raise HTTPException(409, "This scan has used the spend limit for one scan"
                            + (" on the platform's model key and cannot continue." if budget.key_owner() == "platform"
                               else ". Ask an administrator to raise the limit in Settings, then continue it."))
    if job["workspace_id"]:
        try:
            budget.day_allowance(job["workspace_id"])
        except budget.DailyLimitReached as exc:
            raise HTTPException(429, str(exc))
    try:
        scan_jobs.resume(scan_id, scan_body.make, continuing=True, spec_update={"max_spend_usd": left})
    except scan_jobs.ResumeRefused as exc:
        raise HTTPException(409, str(exc))
    except scan_jobs.QueueFull as exc:
        raise HTTPException(429, str(exc))
    from core import auth
    auth.record_event(getattr(request.state, "user", None), "scan_continued", f"scan {scan_id}: ${left:.2f} left of the ceiling")
    return {k: v for k, v in scan_jobs.view(scan_id).items() if k != "result"}


@router.get("/api/projects/{project_id}/scans/active")
def project_active_scans(project_id: int):
    """B-095: the project's queued and running scans, and its latest scan if that one failed or was cancelled, so a reloaded page can find them."""
    workspace_id = db.workspace_id_for_project(project_id)
    return scan_jobs.active_for_project(workspace_id) if workspace_id else []


@router.get("/api/projects/{project_id}/usage")
def project_usage(project_id: int):
    """What the meter shows: the project's spend today against the day ceiling, and its running scan against the scan ceiling."""
    workspace_id = db.workspace_id_for_project(project_id)
    day_ceiling, scan_ceiling = budget.effective_limit("day"), budget.effective_limit("scan")
    spent = spend_log.spend_today(workspace_id) if workspace_id else 0.0
    running = job_store.running_for_workspace(workspace_id) if workspace_id else None
    return {"key_owner": budget.key_owner(), "warn_at": list(budget.THRESHOLDS),
            "day": {"spent_usd": spent, "ceiling_usd": day_ceiling, "percent": round(spent / day_ceiling * 100, 1)},
            "running": None if running is None else {"job_id": running["id"], "stage": running["stage"], "spent_usd": running["cost_usd"],
                                                     "ceiling_usd": scan_ceiling, "percent": round(running["cost_usd"] / scan_ceiling * 100, 1)}}


@router.get("/api/scans/{scan_id}/trace")
def scan_trace(scan_id: int, request: Request):
    _visible_job(request, scan_id)
    spans, events = trace_store.spans_for_job(scan_id), trace_store.events_for_job(scan_id)
    return {"scan_id": scan_id, "spans": spans, "events": events, "warnings": [e for e in events if e["kind"] == "warning"]}


@router.get("/api/workspace/{workspace_id}/findings/{finding_id}/chain")
def finding_chain(workspace_id: int, finding_id: str):
    return {"workspace_id": workspace_id, "finding_id": finding_id, "chain": trace_store.chain(workspace_id, finding_id)}
