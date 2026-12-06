"""
memory/agent_score_store.py — B-098 phase 2 (ADR-045): per-agent scores and fixture eval runs.

`agent_scores`: one row per agent per scan (source `rule`: the rule evaluator; `judge`: the judge model, advisory only) and per fixture eval
(source `fixture`), with the model and the prompt-version digest it was measured with. `eval_runs`: one row per fixture run.
Only numbers, booleans and fixed names are stored (core/agent_scores.py checks): no source, prompt, model text or key.
"""

from __future__ import annotations

import json
import sqlite3
import statistics
from datetime import datetime

import memory.db as db

_DDL = """
CREATE TABLE IF NOT EXISTS agent_scores (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id         TEXT,
    job_id         INTEGER,
    workspace_id   INTEGER,
    eval_run_id    INTEGER,
    agent          TEXT    NOT NULL,
    source         TEXT    NOT NULL,
    score          REAL,
    detail         TEXT,
    model          TEXT,
    provider       TEXT,
    prompt_version TEXT,
    created_at     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_scores_agent ON agent_scores(agent, source, model, prompt_version);
CREATE TABLE IF NOT EXISTS eval_runs (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    fixture        TEXT    NOT NULL,
    mode           TEXT    NOT NULL,
    split          TEXT,
    status         TEXT    DEFAULT 'ok',
    model          TEXT,
    provider       TEXT,
    prompt_version TEXT,
    recording      TEXT,
    scores         TEXT,
    cost_usd       REAL    DEFAULT 0,
    created_at     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_eval_runs_fixture ON eval_runs(fixture, mode);
"""


def _connect() -> sqlite3.Connection:
    db.ensure_schema()
    conn = sqlite3.connect(str(db._DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _read(sql: str, args: tuple = ()) -> list[dict]:
    with db._lock:
        conn = _connect()
        try:
            return [dict(r) for r in conn.execute(sql, args).fetchall()]
        finally:
            conn.close()


def add_scores(rows: list[dict]) -> None:
    """rows: dicts with agent, source, score, detail (a dict of numbers) and the run's identity."""
    if not rows:
        return
    now = datetime.now().isoformat()
    with db._lock:
        conn = _connect()
        try:
            conn.executemany(
                "INSERT INTO agent_scores (run_id, job_id, workspace_id, eval_run_id, agent, source, score, detail, model, provider, prompt_version, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(r.get("run_id"), r.get("job_id"), r.get("workspace_id"), r.get("eval_run_id"), r["agent"], r["source"], r.get("score"),
                  json.dumps(r.get("detail") or {}), r.get("model"), r.get("provider"), r.get("prompt_version"), now) for r in rows])
            conn.commit()
        finally:
            conn.close()


def add_eval_run(fixture: str, mode: str, split: str, status: str, model: str, provider: str, prompt_version: str, recording: str,
                 scores: dict, cost_usd: float) -> int:
    with db._lock:
        conn = _connect()
        try:
            cur = conn.execute(
                "INSERT INTO eval_runs (fixture, mode, split, status, model, provider, prompt_version, recording, scores, cost_usd, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (fixture, mode, split, status, model, provider, prompt_version, recording, json.dumps(scores), cost_usd, datetime.now().isoformat()))
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()


def get_eval_run(run_id: int) -> dict | None:
    rows = _read("SELECT * FROM eval_runs WHERE id=?", (run_id,))
    if not rows:
        return None
    rows[0]["scores"] = json.loads(rows[0]["scores"] or "{}")
    return rows[0]


def versions(agent: str, source: str) -> list[dict]:
    """The agent's score by (model, prompt version): how many scores and their mean, oldest version first."""
    rows = _read("SELECT model, prompt_version, score, created_at FROM agent_scores WHERE agent=? AND source=? AND score IS NOT NULL ORDER BY id", (agent, source))
    grouped: dict[tuple, list] = {}
    for r in rows:
        grouped.setdefault((r["model"], r["prompt_version"]), []).append(r)
    return [{"model": m, "prompt_version": p, "n": len(v), "mean": round(statistics.mean(x["score"] for x in v), 4), "first": v[0]["created_at"]}
            for (m, p), v in grouped.items()]


def scores_for_run(run_id: str) -> list[dict]:
    rows = _read("SELECT * FROM agent_scores WHERE run_id=? ORDER BY id", (run_id,))
    for r in rows:
        r["detail"] = json.loads(r["detail"] or "{}")
    return rows


def gate_scores(agent: str, model: str | None = None) -> list[float]:
    """The scores a release or a default-model decision may rest on: rule checks and fixtures, never the judge (ADR-045, engineer 2026-12-06)."""
    rows = _read("SELECT score FROM agent_scores WHERE agent=? AND source IN ('rule', 'fixture') AND score IS NOT NULL"
                 + (" AND model=?" if model else ""), (agent, model) if model else (agent,))
    return [r["score"] for r in rows]
