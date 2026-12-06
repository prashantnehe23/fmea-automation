"""
memory/scan_jobs.py — B-060 (ADR-042): the scan_jobs table. One row per scan, whatever its state; its id is the id
everywhere (routes, events, UI). Created idempotently on first use; B-062 brings it into the numbered migrations.
The request's code is not stored while a job waits or runs; a finished job keeps it only as long as source retention allows.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime

import memory.db as db

_DDL = """CREATE TABLE IF NOT EXISTS scan_jobs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    kind            TEXT    NOT NULL,
    state           TEXT    NOT NULL,
    workspace_id    INTEGER,
    owner_user_id   INTEGER,
    created_at      TEXT    NOT NULL,
    started_at      TEXT,
    finished_at     TEXT,
    stage           TEXT    DEFAULT '',
    stages_done     TEXT    DEFAULT '[]',
    cost_usd        REAL    DEFAULT 0,
    budget_reached  INTEGER DEFAULT 0,
    run_id          TEXT,
    result_scan_id  INTEGER,
    error_stage     TEXT,
    error_message   TEXT,
    cancel_requested INTEGER DEFAULT 0,
    result_json     TEXT,
    source_text     TEXT,
    workspace_json  TEXT
)"""
RUNNING_STATES = ("queued", "running")


def _connect() -> sqlite3.Connection:
    db.ensure_schema()                                   # B-062: the table is made by migration 2
    conn = sqlite3.connect(str(db._DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _now() -> str:
    return datetime.now().isoformat()


def _write(sql: str, args: tuple = ()) -> int:
    with db._lock:
        conn = _connect()
        try:
            cur = conn.execute(sql, args)
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()


def create(kind: str, workspace_id: int | None, owner_user_id: int | None) -> int:
    return _write("INSERT INTO scan_jobs (kind, state, workspace_id, owner_user_id, created_at) VALUES (?, 'queued', ?, ?, ?)",
                  (kind, workspace_id, owner_user_id, _now()))


def mark_started(job_id: int) -> bool:
    """queued -> running; False when the job was cancelled while it waited."""
    with db._lock:
        conn = _connect()
        try:
            cur = conn.execute("UPDATE scan_jobs SET state='running', started_at=? WHERE id=? AND state='queued'", (_now(), job_id))
            conn.commit()
            return cur.rowcount == 1
        finally:
            conn.close()


def set_stage(job_id: int, stage: str, done: list[str], cost_usd: float, run_id: str | None) -> None:
    _write("UPDATE scan_jobs SET stage=?, stages_done=?, cost_usd=?, run_id=COALESCE(?, run_id) WHERE id=?",
           (stage, json.dumps(done), cost_usd, run_id, job_id))


def finish(job_id: int, state: str, *, result: dict | None = None, error_stage: str | None = None, error_message: str | None = None,
           cost_usd: float | None = None, source: str | None = None, workspace: dict | None = None) -> None:
    result_scan_id = (result or {}).get("db_scan_id")
    _write("UPDATE scan_jobs SET state=?, finished_at=?, result_json=?, result_scan_id=?, budget_reached=?, error_stage=?, error_message=?,"
           " cost_usd=COALESCE(?, cost_usd), source_text=?, workspace_json=? WHERE id=?",
           (state, _now(), json.dumps(result, default=str) if result is not None else None, result_scan_id,
            int(bool((result or {}).get("budget_reached"))), error_stage, error_message, cost_usd, source,
            json.dumps(workspace) if workspace else None, job_id))


def request_cancel(job_id: int) -> None:
    _write("UPDATE scan_jobs SET cancel_requested=1 WHERE id=?", (job_id,))


def cancel_queued(job_id: int) -> bool:
    with db._lock:
        conn = _connect()
        try:
            cur = conn.execute("UPDATE scan_jobs SET state='cancelled', finished_at=? WHERE id=? AND state='queued'", (_now(), job_id))
            conn.commit()
            return cur.rowcount == 1
        finally:
            conn.close()


def get(job_id: int, with_result: bool = True) -> dict | None:
    with db._lock:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM scan_jobs WHERE id=?", (job_id,)).fetchone()
        finally:
            conn.close()
    if row is None:
        return None
    job = dict(row)
    job["stages_done"] = json.loads(job["stages_done"] or "[]")
    job["result"] = json.loads(job["result_json"]) if with_result and job["result_json"] else None
    job["workspace"] = json.loads(job["workspace_json"]) if job["workspace_json"] else None
    job["budget_warnings"] = json.loads(job.get("budget_warnings") or "[]")
    for k in ("result_json", "workspace_json"):
        job.pop(k)
    return job


def fail_interrupted(reason: str, resumable_reason: str | None = None) -> int:
    """At start-up: a job that was queued or running when the server stopped did not finish. One with finished stages kept
    (B-071) says it can be resumed; the rest must be started again."""
    sql = ("UPDATE scan_jobs SET state='failed', finished_at=?, error_stage=COALESCE(NULLIF(stage, ''), 'queued'), error_message=?"
           " WHERE state IN ('queued', 'running')")
    kept = " AND id IN (SELECT job_id FROM scan_checkpoints WHERE stage<>'_inputs')"
    with db._lock:
        conn = _connect()
        try:
            n = 0
            if resumable_reason:
                n += conn.execute(sql + kept, (_now(), resumable_reason)).rowcount
            n += conn.execute(sql, (_now(), reason)).rowcount
            conn.commit()
            return n
        finally:
            conn.close()


def purge_sources(cutoff_iso: str) -> None:
    _write("DELETE FROM scan_checkpoints WHERE job_id IN (SELECT id FROM scan_jobs WHERE finished_at < ?)", (cutoff_iso,))      # B-071
    _write("UPDATE scan_jobs SET source_text=NULL, run_json=NULL WHERE finished_at < ?", (cutoff_iso,))


# ── B-071 (ADR-043): run state a failed or cancelled scan can be resumed from ──────────────────────────────

def save_run(job_id: int, source: str, workspace: dict | None, spec: dict | None) -> None:
    """What a resume needs to run the scan again: the source, the workspace and the run arguments. Kept like the source."""
    _write("UPDATE scan_jobs SET source_text=?, workspace_json=?, run_json=? WHERE id=?",
           (source, json.dumps(workspace) if workspace else None, json.dumps(spec, default=str) if spec is not None else None, job_id))


def put_checkpoint(job_id: int, stage: str, key: str, output_json: str) -> None:
    _write("INSERT OR REPLACE INTO scan_checkpoints (job_id, stage, key, output_json, created_at) VALUES (?, ?, ?, ?, ?)",
           (job_id, stage, key, output_json, _now()))


def get_checkpoint(job_id: int, stage: str, key: str) -> str | None:
    with db._lock:
        conn = _connect()
        try:
            row = conn.execute("SELECT output_json FROM scan_checkpoints WHERE job_id=? AND stage=? AND key=?", (job_id, stage, key)).fetchone()
        finally:
            conn.close()
    return row[0] if row else None


def checkpoint_stages(job_id: int) -> list[str]:
    """The stages with at least one finished unit (the inputs record is not one)."""
    with db._lock:
        conn = _connect()
        try:
            return [r[0] for r in conn.execute("SELECT DISTINCT stage FROM scan_checkpoints WHERE job_id=? AND stage<>'_inputs'", (job_id,))]
        finally:
            conn.close()


def delete_checkpoints(job_id: int) -> None:
    _write("DELETE FROM scan_checkpoints WHERE job_id=?", (job_id,))


def run_spec(job_id: int) -> dict | None:
    with db._lock:
        conn = _connect()
        try:
            row = conn.execute("SELECT run_json FROM scan_jobs WHERE id=?", (job_id,)).fetchone()
        finally:
            conn.close()
    return json.loads(row[0]) if row and row[0] else None


def set_resume(job_id: int, from_stage: str) -> None:
    _write("UPDATE scan_jobs SET resumed_from_stage=? WHERE id=?", (from_stage, job_id))


def requeue(job_id: int, from_stage: str) -> bool:
    """failed or cancelled -> queued for another attempt, keeping what it cost so far."""
    with db._lock:
        conn = _connect()
        try:
            cur = conn.execute("UPDATE scan_jobs SET state='queued', attempt=attempt+1, resumed_from_stage=?, finished_at=NULL, error_stage=NULL,"
                               " error_message=NULL, cancel_requested=0, budget_reached=0 WHERE id=? AND (state IN ('failed', 'cancelled')"
                               " OR (state='completed' AND budget_reached=1))", (from_stage, job_id))
            conn.commit()
            return cur.rowcount == 1
        finally:
            conn.close()


# ── B-097 (ADR-044): warnings and the estimate a job started with ───────────────────────────────────────────

def add_budget_warning(job_id: int, warning: dict) -> None:
    with db._lock:
        conn = _connect()
        try:
            row = conn.execute("SELECT budget_warnings FROM scan_jobs WHERE id=?", (job_id,)).fetchone()
            seen = json.loads(row[0] or "[]") if row else []
            conn.execute("UPDATE scan_jobs SET budget_warnings=? WHERE id=?", (json.dumps(seen + [warning]), job_id))
            conn.commit()
        finally:
            conn.close()


def set_estimate(job_id: int, usd: float) -> None:
    _write("UPDATE scan_jobs SET estimate_usd=? WHERE id=?", (usd, job_id))


def recent_ratios(workspace_id: int, n: int = 5) -> list[float]:
    """actual cost / raw estimate of the project's last *n* scans that finished, for calibrating the next estimate."""
    with db._lock:
        conn = _connect()
        try:
            rows = conn.execute("SELECT cost_usd, estimate_usd FROM scan_jobs WHERE workspace_id=? AND state='completed' AND budget_reached=0"
                                " AND estimate_usd > 0 AND cost_usd > 0 AND kind IN ('scan', 'github_scan') ORDER BY id DESC LIMIT ?",
                                (workspace_id, n)).fetchall()
        finally:
            conn.close()
    return [r[0] / r[1] for r in rows]


def running_for_workspace(workspace_id: int) -> dict | None:
    with db._lock:
        conn = _connect()
        try:
            row = conn.execute("SELECT id, stage, cost_usd FROM scan_jobs WHERE workspace_id=? AND state='running' AND kind<>'pr_check'"
                               " ORDER BY id DESC LIMIT 1", (workspace_id,)).fetchone()
        finally:
            conn.close()
    return dict(row) if row else None


def project_jobs(workspace_id: int) -> tuple[list[dict], dict | None]:
    """(queued and running jobs, newest first and at most 10; the newest job of all) of a project, pull-request checks left out. B-095."""
    with db._lock:
        conn = _connect()
        try:
            live = conn.execute("SELECT id, state, stage FROM scan_jobs WHERE workspace_id=? AND kind<>'pr_check' AND state IN ('queued','running')"
                                " ORDER BY id DESC LIMIT 10", (workspace_id,)).fetchall()
            newest = conn.execute("SELECT id, state, stage FROM scan_jobs WHERE workspace_id=? AND kind<>'pr_check' ORDER BY id DESC LIMIT 1",
                                  (workspace_id,)).fetchone()
        finally:
            conn.close()
    return [dict(r) for r in live], (dict(newest) if newest else None)
