"""
memory/spend_log.py — B-063: USD spent on a project's scans per UTC day (the daily ceiling).

Its own small module and table, created idempotently on first use; B-062 brings the table into the numbered migrations.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

import memory.db as db

_DDL = """CREATE TABLE IF NOT EXISTS spend_log (
    workspace_id INTEGER NOT NULL,
    day          TEXT    NOT NULL,
    usd          REAL    NOT NULL DEFAULT 0,
    PRIMARY KEY (workspace_id, day)
)"""


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _connect() -> sqlite3.Connection:
    db.ensure_schema()                                   # B-062: the table is made by migration 2
    conn = sqlite3.connect(str(db._DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def spend_today(workspace_id: int) -> float:
    with db._lock:
        conn = _connect()
        try:
            row = conn.execute("SELECT usd FROM spend_log WHERE workspace_id=? AND day=?", (workspace_id, _today())).fetchone()
            return float(row["usd"]) if row else 0.0
        finally:
            conn.close()


def add_spend(workspace_id: int, usd: float) -> None:
    with db._lock:
        conn = _connect()
        try:
            conn.execute("INSERT INTO spend_log (workspace_id, day, usd) VALUES (?, ?, ?) "
                         "ON CONFLICT(workspace_id, day) DO UPDATE SET usd = usd + excluded.usd", (workspace_id, _today(), usd))
            conn.commit()
        finally:
            conn.close()
