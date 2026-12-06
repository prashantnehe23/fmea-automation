"""
memory/trace_store.py — B-098 (ADR-045): the agent decision trace. One span per stage per scan and small events for decisions.
Ids, counts, numbers and closed lists of kinds and reasons only: the writer in core/trace.py refuses anything else.
"""

from __future__ import annotations

import json
import sqlite3
import statistics
from datetime import datetime, timedelta

import memory.db as db

_DDL = """
CREATE TABLE IF NOT EXISTS trace_spans (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id            TEXT,
    job_id            INTEGER,
    scan_id           INTEGER,
    workspace_id      INTEGER,
    attempt           INTEGER DEFAULT 1,
    stage             TEXT    NOT NULL,
    started_at        TEXT    NOT NULL,
    duration_ms       REAL    DEFAULT 0,
    status            TEXT    DEFAULT 'ok',
    model             TEXT,
    provider          TEXT,
    prompt_version    TEXT,
    prompt_tokens     INTEGER DEFAULT 0,
    completion_tokens INTEGER DEFAULT 0,
    cost_usd          REAL    DEFAULT 0,
    items_in          INTEGER,
    items_out         INTEGER,
    repairs           INTEGER DEFAULT 0,
    truncated         INTEGER DEFAULT 0,
    from_checkpoint   INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_trace_spans_job ON trace_spans(job_id);
CREATE INDEX IF NOT EXISTS idx_trace_spans_stage ON trace_spans(stage, model);
CREATE TABLE IF NOT EXISTS trace_events (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id       TEXT,
    job_id       INTEGER,
    workspace_id INTEGER,
    stage        TEXT    NOT NULL,
    finding_id   TEXT,
    kind         TEXT    NOT NULL,
    reason       TEXT,
    n            INTEGER,
    detail       TEXT,
    ts           TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_trace_events_job ON trace_events(job_id);
CREATE INDEX IF NOT EXISTS idx_trace_events_finding ON trace_events(workspace_id, finding_id);
"""


def _connect() -> sqlite3.Connection:
    db.ensure_schema()
    conn = sqlite3.connect(str(db._DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _write(sql: str, args: tuple = ()) -> None:
    with db._lock:
        conn = _connect()
        try:
            conn.execute(sql, args)
            conn.commit()
        finally:
            conn.close()


def _read(sql: str, args: tuple = ()) -> list[dict]:
    with db._lock:
        conn = _connect()
        try:
            return [dict(r) for r in conn.execute(sql, args).fetchall()]
        finally:
            conn.close()


def add_span(**f) -> None:
    cols = ("run_id", "job_id", "scan_id", "workspace_id", "attempt", "stage", "started_at", "duration_ms", "status", "model", "provider",
            "prompt_version", "prompt_tokens", "completion_tokens", "cost_usd", "items_in", "items_out", "repairs", "truncated", "from_checkpoint")
    _write(f"INSERT INTO trace_spans ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", tuple(f.get(c) for c in cols))


def add_event(run_id, job_id, workspace_id, stage, finding_id, kind, reason, n, detail: dict | None) -> None:
    _write("INSERT INTO trace_events (run_id, job_id, workspace_id, stage, finding_id, kind, reason, n, detail, ts) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
           (run_id, job_id, workspace_id, stage, finding_id, kind, reason, n, json.dumps(detail) if detail else None, datetime.now().isoformat()))


def spans_for_job(job_id: int) -> list[dict]:
    return _read("SELECT * FROM trace_spans WHERE job_id=? ORDER BY id", (job_id,))


def events_for_job(job_id: int, kind: str | None = None) -> list[dict]:
    rows = _read("SELECT * FROM trace_events WHERE job_id=?" + (" AND kind=?" if kind else "") + " ORDER BY id", (job_id, kind) if kind else (job_id,))
    for r in rows:
        r["detail"] = json.loads(r["detail"]) if r["detail"] else {}
    return rows


def chain(workspace_id: int, finding_id: str) -> list[dict]:
    """What the scans did to one finding, oldest first; the human adjustments from the audit table are merged in by time."""
    rows = _read("SELECT * FROM trace_events WHERE workspace_id=? AND finding_id=? ORDER BY id", (workspace_id, finding_id))
    for r in rows:
        r["detail"] = json.loads(r["detail"]) if r["detail"] else {}
    human = _read("SELECT created_at AS ts, new_s, new_o, new_d, new_rpn, COALESCE(source, 'manual') AS source FROM adjustments"
                  " WHERE workspace_id=? AND finding_id=? ORDER BY id", (workspace_id, finding_id))
    rows += [{"kind": "human_adjustment", "stage": "human", "finding_id": finding_id, "reason": h["source"], "n": None, "ts": h["ts"],
              "detail": {"severity": h["new_s"], "occurrence": h["new_o"], "detection": h["new_d"], "rpn": h["new_rpn"]}} for h in human]
    return sorted(rows, key=lambda r: r["ts"])


def baseline(stage: str, model: str, exclude_run: str | None, limit: int = 10) -> dict:
    """Medians of this stage's earlier spans for this model: duration, tokens, and items out (None with fewer than 3 samples)."""
    rows = _read("SELECT duration_ms, prompt_tokens + completion_tokens AS tokens, items_out FROM trace_spans WHERE stage=? AND model=?"
                 " AND status='ok' AND from_checkpoint=0 AND (run_id IS NULL OR run_id<>?) ORDER BY id DESC LIMIT ?",
                 (stage, model, exclude_run or "", limit))
    if len(rows) < 3:
        return {"samples": len(rows)}
    items = [r["items_out"] for r in rows if r["items_out"] is not None]
    return {"samples": len(rows), "duration_ms": statistics.median(r["duration_ms"] for r in rows),
            "tokens": statistics.median(r["tokens"] for r in rows), "items_out": statistics.median(items) if len(items) >= 3 else None}


def count_history(workspace_id: int, stage: str, exclude_run: str | None, limit: int = 10) -> list[int]:
    rows = _read("SELECT items_out FROM trace_spans WHERE workspace_id=? AND stage=? AND items_out IS NOT NULL AND status='ok'"
                 " AND from_checkpoint=0 AND (run_id IS NULL OR run_id<>?) ORDER BY id DESC LIMIT ?", (workspace_id, stage, exclude_run or "", limit))
    return [r["items_out"] for r in rows]


def backfill_scan_id(run_id: str, scan_id: int) -> None:
    _write("UPDATE trace_spans SET scan_id=? WHERE run_id=?", (scan_id, run_id))


def purge(days: int) -> None:
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    _write("DELETE FROM trace_events WHERE ts < ?", (cutoff,))
    _write("DELETE FROM trace_spans WHERE started_at < ?", (cutoff,))


def delete_for_workspace(workspace_id: int) -> None:
    """A project's traces go with the project (ADR-045 decision, engineer 2026-12-06)."""
    _write("DELETE FROM trace_events WHERE workspace_id=?", (workspace_id,))
    _write("DELETE FROM trace_spans WHERE workspace_id=?", (workspace_id,))
