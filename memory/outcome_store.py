"""
memory/outcome_store.py — B-068 (ADR-046): the outcome events, one per decision about a finding.

Written in the places that already record the decision, in the same transaction (`insert` takes the caller's connection). Ids, a
username, numbers and closed names only (core/outcomes.py holds the lists). Counting starts the day this ships: nothing is backfilled.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta

import memory.db as db

_DDL = """
CREATE TABLE IF NOT EXISTS outcome_events (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id   INTEGER NOT NULL,
    finding_id     TEXT    NOT NULL,
    scan_id        INTEGER,
    signal         TEXT    NOT NULL,
    polarity       TEXT    NOT NULL,
    source         TEXT    NOT NULL,
    actor          TEXT,
    agent          TEXT,
    model          TEXT,
    prompt_version TEXT,
    confidence     REAL    DEFAULT 1.0,
    detail         TEXT,
    at             TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_outcome_events_ws ON outcome_events(workspace_id, finding_id, id);
CREATE INDEX IF NOT EXISTS idx_outcome_events_agent ON outcome_events(agent, model, prompt_version);
"""


def insert(conn: sqlite3.Connection, workspace_id: int, finding_id: str, signal: str, polarity: str, source: str, actor: str | None,
           detail: dict | None, *, scan_id: int | None = None, agent: str | None = None, model: str | None = None,
           prompt_version: str | None = None, trace_kind: str | None = None, confidence: float = 1.0) -> None:
    """One event, on the caller's connection (no commit). With *trace_kind* the agent, model and prompt version are read from the
    trace (ADR-045): the stage of the finding's latest event of that kind and the model and digest of that run's span."""
    now = datetime.now().isoformat()
    if trace_kind:
        conn.execute(
            "INSERT INTO outcome_events (workspace_id, finding_id, scan_id, signal, polarity, source, actor, agent, model, prompt_version, confidence, detail, at)"
            " SELECT ?, ?, ?, ?, ?, ?, ?, e.stage, s.model, s.prompt_version, ?, ?, ? FROM (SELECT 1) AS one"
            " LEFT JOIN (SELECT run_id, stage FROM trace_events WHERE workspace_id=? AND finding_id=? AND kind=? ORDER BY id DESC LIMIT 1) AS e ON 1=1"
            " LEFT JOIN trace_spans s ON s.run_id = e.run_id AND s.stage = e.stage",
            (workspace_id, finding_id, scan_id, signal, polarity, source, actor, confidence, json.dumps(detail or {}), now, workspace_id, finding_id, trace_kind))
    else:
        conn.execute(
            "INSERT INTO outcome_events (workspace_id, finding_id, scan_id, signal, polarity, source, actor, agent, model, prompt_version, confidence, detail, at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (workspace_id, finding_id, scan_id, signal, polarity, source, actor, agent, model, prompt_version, confidence, json.dumps(detail or {}), now))


def _read(sql: str, args: tuple = ()) -> list[dict]:
    with db._lock:
        conn = db.get_db()
        try:
            rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
        finally:
            conn.close()
    for r in rows:
        if "detail" in r:
            r["detail"] = json.loads(r["detail"] or "{}")
    return rows


def events(workspace_id: int | None = None, days: int = 90) -> list[dict]:
    since = (datetime.now() - timedelta(days=days)).isoformat()
    if workspace_id is None:
        return _read("SELECT * FROM outcome_events WHERE at >= ? ORDER BY id", (since,))
    return _read("SELECT * FROM outcome_events WHERE workspace_id=? AND at >= ? ORDER BY id", (workspace_id, since))


def remove_proposal_event(proposal_id: int) -> None:
    """A proposal whose apply failed is reopened for a retry: its decision event goes with the claim."""
    with db._lock:
        conn = db.get_db()
        try:
            conn.execute("DELETE FROM outcome_events WHERE signal IN ('proposal_applied', 'proposal_dismissed')"
                         " AND json_extract(detail, '$.proposal_id') = ?", (proposal_id,))
            conn.commit()
        finally:
            conn.close()


def delete_for_workspace(workspace_id: int) -> None:
    """A project's outcomes go with the project."""
    with db._lock:
        conn = db.get_db()
        try:
            conn.execute("DELETE FROM outcome_events WHERE workspace_id=?", (workspace_id,))
            conn.commit()
        finally:
            conn.close()
