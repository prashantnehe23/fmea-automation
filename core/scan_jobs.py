"""
core/scan_jobs.py — B-060 (ADR-042): scans as durable jobs.

submit() records a job (memory/scan_jobs.py), queues it on a bounded worker pool and returns at once; the HTTP stream only
watches. A job's id is the scan id everywhere. PR checks run on their own small slot so long scans cannot starve CI.
Cancel is cooperative (core/job_context.py); a restart fails every job that had not finished (recover()).
"""

from __future__ import annotations

import os
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass

from core import budget, checkpoints, job_context, trace
from core.job_context import ScanCommitError
from core.provider_block import ProviderBlocked
from memory import scan_jobs as store

RESTART_REASON = "The server restarted while this scan was running or waiting. Start it again."
RESTART_RESUMABLE_REASON = "The server restarted while this scan was running. Its finished stages are kept: resume it, or start it again."


class QueueFull(RuntimeError):
    """Every worker is busy and the queue is full; nothing was started."""


@dataclass
class Handle:
    job_id: int
    future: Future


class Broker:
    """What a running job has announced so far, for any number of readers that attach, leave and come back."""

    def __init__(self) -> None:
        self.events: list[tuple[str | None, dict]] = []
        self.closed = False
        self._lock = threading.Lock()

    def publish(self, payload: dict, event: str | None = None) -> None:
        with self._lock:
            self.events.append((event, payload))

    def close(self) -> None:
        self.closed = True

    def since(self, index: int) -> list[tuple[str | None, dict]]:
        with self._lock:
            return self.events[index:]


_lock = threading.Lock()
_waiting: set[int] = set()
_brokers: dict[int, Broker] = {}
_pools: dict[str, ThreadPoolExecutor] = {}


def _int_env(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


def workers() -> int:
    return _int_env("FMEA_SCAN_WORKERS", 2)


def queue_limit() -> int:
    return _int_env("FMEA_SCAN_QUEUE", 20)


def _pool(kind: str) -> ThreadPoolExecutor:
    name = "pr" if kind == "pr_check" else "main"
    with _lock:
        if name not in _pools:
            size = _int_env("FMEA_PR_CHECK_WORKERS", 1) if name == "pr" else workers()
            _pools[name] = ThreadPoolExecutor(max_workers=size, thread_name_prefix=f"scan-{name}")
        return _pools[name]


def reset_for_tests() -> None:
    with _lock:
        pools = list(_pools.values())
        _pools.clear()
        _waiting.clear()
        _brokers.clear()
    for p in pools:
        p.shutdown(wait=True, cancel_futures=True)


def recover() -> int:
    """Start-up: jobs that were queued or running when the server stopped are failed with a plain reason."""
    return store.fail_interrupted(RESTART_REASON, RESTART_RESUMABLE_REASON)


def can_view_job(user: dict | None, job: dict) -> bool:
    """One place that decides who sees a job (B-064): a member of its project, else its creator, and administrators."""
    from fastapi import HTTPException
    from core import access
    try:
        access.check_job(user, job, "read")
    except HTTPException:
        return False
    return True


def _warn(job_id: int, broker: Broker, percent: int, spent: float, limit: float) -> None:
    """B-097: tell the job's watchers, and remember it for those who attach later, that spend reached a threshold."""
    event = {"stage": "budget_warning", "percent": percent, "spent_usd": round(spent, 4), "limit_usd": round(limit, 4)}
    store.add_budget_warning(job_id, event)
    broker.publish(event)


def _error_event(exc: BaseException) -> dict:
    from core.llm_errors import scan_error_event
    if isinstance(exc, ScanCommitError):
        return {"stage": "error", "msg": f"The scan finished but could not be saved ({exc.step}). Nothing was changed; start it again. "
                                         "The details are in the API server log.", "code": "scan_not_saved", "action": None}
    if isinstance(exc, job_context.ScanCancelled):
        return {"stage": "error", "msg": "The scan was cancelled.", "code": "cancelled", "action": None}
    return scan_error_event(exc)


def submit(kind: str, body, *, workspace_id: int | None = None, owner_id: int | None = None,
           source: str | None = None, workspace: dict | None = None, spec: dict | None = None, estimate_usd: float | None = None) -> Handle:
    """Queue a job. *body(job_id, on_progress)* runs on a worker and returns (result dict, extra complete-event fields).
    *spec* is what a resume needs besides the source and workspace to run the same scan again (B-071)."""
    main = kind != "pr_check"
    with _lock:
        if main and len(_waiting) >= queue_limit():
            raise QueueFull("The scan queue is full; try again when one has finished.")
        job_id = store.create(kind, workspace_id, owner_id)
        if estimate_usd:
            store.set_estimate(job_id, estimate_usd)          # B-097: the raw estimate, so later estimates can be calibrated
        broker = _brokers[job_id] = Broker()
        if main:
            _waiting.add(job_id)
    future: Future = Future()
    _pool(kind).submit(_run, job_id, body, broker, future, main, source, workspace, spec)
    return Handle(job_id, future)


def _run(job_id: int, body, broker: Broker, future: Future, main: bool, source, workspace, spec=None, continuing: bool = False) -> None:
    with _lock:
        _waiting.discard(job_id)
    if not store.mark_started(job_id):                     # cancelled while it waited
        broker.publish({"stage": "error", "msg": "The scan was cancelled.", "code": "cancelled", "action": None}, "error")
        broker.close()
        future.set_exception(job_context.ScanCancelled("The scan was cancelled."))
        return
    token = job_context.bind(job_id)
    seen: list[str] = []
    first = store.get(job_id, with_result=False)
    before = float(first["cost_usd"] or 0)                                         # B-071: what earlier attempts cost
    warnings = budget.Warnings(lambda percent, spent, limit: _warn(job_id, broker, percent, spent, limit),        # B-097
                               base_usd=before if continuing else 0.0, seen=[w["percent"] for w in first["budget_warnings"]] if continuing else ())
    keep = _keep_source(source) if main else None
    if keep:                                                                        # B-071: what a resume needs, kept like the source
        store.save_run(job_id, keep, workspace, spec)

    def on_progress(stage: str) -> None:
        tracker = budget._tracker.get()
        from core.telemetry import get_run_id
        store.set_stage(job_id, stage, list(seen), before + (tracker.spent_usd if tracker else 0.0), get_run_id())
        seen.append(stage)
        broker.publish({"stage": stage, "status": "running"})

    try:
        with budget.warning_sink(warnings), trace.warning_sink(lambda stage, reason, n: broker.publish(     # B-072: on the progress stream
                {"stage": "stage_warning", "in_stage": stage, "reason": reason, "n": n})):
            result, extra = body(job_id, on_progress)
        store.finish(job_id, "completed", result=result, source=keep, workspace=workspace if keep else None)
        if not result.get("budget_reached"):
            store.delete_checkpoints(job_id)                # B-071: the result is the record; a budget-stopped scan keeps its units (B-097)
        broker.publish({"stage": "complete", "scan_id": job_id, "result": result, **(extra or {})})
        future.set_result(result)
    except job_context.ScanCancelled as exc:
        store.finish(job_id, "cancelled", error_stage=seen[-1] if seen else "", error_message="Cancelled by a person.",
                     source=keep, workspace=workspace if keep else None)
        broker.publish(_error_event(exc), "error")
        future.set_exception(exc)
    except (Exception, ProviderBlocked, budget.BudgetReached) as exc:
        event = _error_event(exc)
        stage = getattr(exc, "step", None) or (seen[-1] if seen else "")
        _log_failure(job_id, stage, event, exc)                    # B-067: the one record of this failure
        store.finish(job_id, "failed", error_stage=stage, error_message=event["msg"], source=keep, workspace=workspace if keep else None)
        broker.publish(event, "error")
        future.set_exception(exc)
    finally:
        broker.close()
        checkpoints.end(job_id)
        job_context.unbind(token)
        job_context.forget(job_id)


def _log_failure(job_id: int, stage: str, event: dict, exc: BaseException) -> None:
    """One structured log record per failed scan: ids, project name, stage, error code. No exception text, code or key."""
    from core import logs
    job = store.get(job_id, with_result=False) or {}
    project = ""
    if job.get("workspace_id"):
        from memory import trace_store
        row = trace_store._read("SELECT customer, project FROM workspaces WHERE id=?", (job["workspace_id"],))
        project = f"{row[0]['customer']} / {row[0]['project']}" if row else ""
    logs.scan_failed(job_id, job.get("run_id"), project, stage, event.get("code") or "scan_failed", exc, job.get("kind") or "")


def _keep_source(source: str | None) -> str | None:
    if source is None:
        return None
    from core.retention import retention_days
    return source if retention_days() > 0 else None


def cancel(job_id: int) -> str | None:
    """Ask a job to stop. Returns its state after the request, or None when there is no such job."""
    job = store.get(job_id, with_result=False)
    if job is None:
        return None
    if job["state"] == "queued":
        if store.cancel_queued(job_id):
            with _lock:
                _waiting.discard(job_id)
            return "cancelled"
    if job["state"] in store.RUNNING_STATES:
        job_context.cancel(job_id)
        store.request_cancel(job_id)
        return "cancelling"
    return job["state"]


class ResumeRefused(RuntimeError):
    """The job cannot be resumed; the message says why in plain words."""


def _resume_point(job: dict, continuing: bool = False) -> str | None:
    """Where a resume picks up, or None when the job cannot be resumed (ADR-043 decision 6). *continuing* is the other case
    (ADR-044): a scan the spend ceiling stopped, which is `completed` with `budget_reached`."""
    right_state = bool(job["state"] == "completed" and job["budget_reached"]) if continuing else job["state"] in ("failed", "cancelled")
    if not right_state or job["kind"] == "pr_check" or not job["source_text"] or store.run_spec(job["id"]) is None:
        return None
    done = store.checkpoint_stages(job["id"])
    if not done:
        return None
    from core.partial_result import STAGES
    named = job["stage"] if continuing else job["error_stage"]
    return named if named in STAGES else max(done, key=STAGES.index)


def resume(job_id: int, make_body, *, continuing: bool = False, spec_update: dict | None = None) -> Handle:
    """Queue another attempt of a failed or cancelled job from its finished units, or (*continuing*) of a scan the spend ceiling
    stopped. *make_body(kind, source, spec)* rebuilds the job's body from what was kept; *spec_update* changes its run arguments
    (the continuation's remaining ceiling). The job keeps its id; its cost adds up across attempts."""
    job = store.get(job_id, with_result=False)
    if job is None or (point := _resume_point(job, continuing)) is None:
        raise ResumeRefused("This scan cannot be resumed: only a failed or cancelled scan whose finished stages are still kept can. Start it again.")
    with _lock:
        if len(_waiting) >= queue_limit():
            raise QueueFull("The scan queue is full; try again when one has finished.")
        if not store.requeue(job_id, point):
            raise ResumeRefused("This scan is already waiting or running.")
        broker = _brokers[job_id] = Broker()
        _waiting.add(job_id)
    future: Future = Future()
    spec = store.run_spec(job_id) | (spec_update or {})
    body = make_body(job["kind"], job["source_text"], spec)
    _pool(job["kind"]).submit(_run, job_id, body, broker, future, True, job["source_text"], job["workspace"], spec, continuing)
    return Handle(job_id, future)


def trace_events(job_id: int) -> list[dict]:
    from memory import trace_store
    return trace_store.events_for_job(job_id, "warning")


def view(job_id: int) -> dict | None:
    job = store.get(job_id)
    if job is None:
        return None
    return {k: job[k] for k in ("id", "kind", "state", "workspace_id", "owner_user_id", "created_at", "started_at", "finished_at", "stage", "stages_done",
                                "cost_usd", "budget_reached", "result_scan_id", "error_stage", "error_message", "attempt", "resumed_from_stage", "budget_warnings")} | {
        "warnings": [{"stage": e["stage"], "reason": e["reason"], "n": e["n"]} for e in trace_events(job_id)],
        "resumable": _resume_point(job) is not None, "continuable": _resume_point(job, True) is not None, "result": job["result"]}


def active_for_project(workspace_id: int) -> list[dict]:
    """What the UI needs to find a project's jobs after a reload (B-095): its queued and running jobs, and its newest job when that one
    failed or was cancelled (with whether it can be resumed). Only id, state and stage."""
    live, newest = store.project_jobs(workspace_id)
    rows = [{"id": j["id"], "state": j["state"], "stage": j["stage"] or ""} for j in live]
    if newest and newest["state"] in ("failed", "cancelled"):
        rows.append({"id": newest["id"], "state": newest["state"], "stage": newest["stage"] or "",
                     "resumable": _resume_point(store.get(newest["id"], with_result=False)) is not None})
    return rows


def stream_events(job_id: int):
    """Yield (payload, event name) pairs: what the job has announced so far, then whatever it announces, until it ends.
    A job no longer in memory (finished earlier, or before a restart) answers from its stored row."""
    broker = _brokers.get(job_id)
    if broker is not None:
        index = 0
        while True:
            fresh = broker.since(index)
            for event, payload in fresh:
                yield payload, event
            index += len(fresh)
            if not fresh and broker.closed:
                return
            if not fresh:
                yield None, None                       # nothing new: the caller waits and asks again
        return
    job = store.get(job_id)
    if job is None:
        return
    if job["state"] == "completed":
        yield {"stage": "complete", "scan_id": job_id, "result": job["result"]}, None
    elif job["state"] in ("failed", "cancelled"):
        yield {"stage": "error", "msg": job["error_message"] or "The scan did not finish.", "code": job["state"], "action": None}, "error"
    else:
        yield {"stage": job["stage"] or "queued", "status": job["state"]}, None
