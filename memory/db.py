"""
memory/db.py — SQLite persistence layer for FMEA scan results.

Database file: memory/fmea.db (next to this module).

Tables:
  workspaces    — customer/project identity
  scans         — full pipeline result JSON, one row per run
  scenarios     — locked failure mode registry with embeddings for semantic dedup
  eval_history  — pipeline eval scores per scan
  scan_snapshots / scan_sources — full findings + scanned files, for the results chat (B-025)
  chat_threads / chat_messages  — persistent conversation per project (B-025)
  chat_proposals                — changes the chat model proposed; applied only on user click (B-025)

Design notes:
  - sqlite3 is in Python stdlib; zero extra dependencies.
  - WAL journal mode: allows concurrent readers alongside one writer.
  - Embeddings stored as BLOB (numpy float32 bytes) for cosine similarity in Python.
  - For cloud/multi-tenant scale, migrate to PostgreSQL + pgvector: only this file changes.
"""

from __future__ import annotations

import contextlib
import json
import re
import sqlite3
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from core.paths import data_dir
from memory import migrations
from core.priority import lowers_catastrophic_severity

_DB_PATH = data_dir(Path(__file__).resolve().parent) / "fmea.db"
_lock = threading.Lock()

# ── Schema ─────────────────────────────────────────────────────────────────────

_DDL = """
CREATE TABLE IF NOT EXISTS workspaces (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    customer          TEXT    NOT NULL,
    project           TEXT    NOT NULL,
    function          TEXT,
    business_tier     TEXT,
    user_type         TEXT,
    business_context  TEXT,
    customer_learning INTEGER DEFAULT 1,
    created_at        TEXT    NOT NULL,
    UNIQUE(customer, project)
);

CREATE TABLE IF NOT EXISTS scans (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id            INTEGER REFERENCES workspaces(id),
    fingerprint             TEXT    NOT NULL,
    timestamp               TEXT    NOT NULL,
    result_json             TEXT    NOT NULL,
    remediation_results_json TEXT,
    llm_calls               INTEGER,
    cost_usd                REAL
);

CREATE TABLE IF NOT EXISTS scenarios (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id      INTEGER NOT NULL REFERENCES workspaces(id),
    first_fingerprint TEXT    NOT NULL,
    failure_mode      TEXT    NOT NULL,
    attack_chain_json TEXT,
    severity          INTEGER,
    occurrence        INTEGER,
    detection         INTEGER,
    rpn               INTEGER,
    embedding         BLOB,
    created_at        TEXT    NOT NULL,
    finding_id        TEXT,
    UNIQUE(workspace_id, finding_id)
);

CREATE TABLE IF NOT EXISTS eval_history (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id      INTEGER REFERENCES workspaces(id),
    scan_id           INTEGER REFERENCES scans(id),
    timestamp         TEXT    NOT NULL,
    overall_passed    INTEGER,
    overall_score     REAL,
    agent_scores_json TEXT,
    llm_calls         INTEGER
);

CREATE TABLE IF NOT EXISTS telemetry (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id            TEXT,
    scan_id           INTEGER,
    workspace_id      INTEGER,
    agent             TEXT    NOT NULL,
    duration_ms       REAL    DEFAULT 0,
    prompt_tokens     INTEGER DEFAULT 0,
    completion_tokens INTEGER DEFAULT 0,
    error             TEXT,
    ts                TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS adjustments (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id  INTEGER NOT NULL REFERENCES workspaces(id),
    failure_mode  TEXT    NOT NULL,
    new_s         INTEGER NOT NULL,
    new_o         INTEGER NOT NULL,
    new_d         INTEGER NOT NULL,
    new_rpn       INTEGER NOT NULL,
    justification TEXT    NOT NULL,
    created_at    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS scan_snapshots (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id  INTEGER NOT NULL REFERENCES workspaces(id),
    scan_id       INTEGER,
    fingerprint   TEXT    NOT NULL,
    findings_json TEXT    NOT NULL,
    created_at    TEXT    NOT NULL,
    UNIQUE(workspace_id, fingerprint)
);

CREATE TABLE IF NOT EXISTS scan_sources (
    snapshot_id INTEGER NOT NULL REFERENCES scan_snapshots(id),
    path        TEXT    NOT NULL,
    content     TEXT    NOT NULL,
    PRIMARY KEY (snapshot_id, path)
);

CREATE TABLE IF NOT EXISTS chat_threads (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL UNIQUE REFERENCES workspaces(id),
    summary      TEXT,
    created_at   TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id         INTEGER NOT NULL REFERENCES chat_threads(id),
    role              TEXT    NOT NULL,
    message_json      TEXT    NOT NULL,
    snapshot_id       INTEGER,
    activity_json     TEXT,
    prompt_tokens     INTEGER DEFAULT 0,
    completion_tokens INTEGER DEFAULT 0,
    cost_usd          REAL    DEFAULT 0,
    summarised        INTEGER DEFAULT 0,
    created_at        TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_proposals (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id    INTEGER NOT NULL REFERENCES chat_threads(id),
    message_id   INTEGER,
    snapshot_id  INTEGER,
    kind         TEXT    NOT NULL,
    failure_mode TEXT    NOT NULL,
    payload_json TEXT    NOT NULL,
    reason       TEXT    NOT NULL,
    status       TEXT    NOT NULL DEFAULT 'proposed',
    result_json  TEXT,
    created_at   TEXT    NOT NULL,
    decided_at   TEXT
);

CREATE TABLE IF NOT EXISTS portfolios (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL,
    created_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS projects (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_id   INTEGER NOT NULL REFERENCES portfolios(id),
    name           TEXT    NOT NULL,
    repo_url       TEXT,
    business_tier  TEXT    NOT NULL DEFAULT 'Tier 1',
    user_type      TEXT    NOT NULL DEFAULT 'external_customers',
    created_at     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    display_name  TEXT    NOT NULL,
    role          TEXT    NOT NULL,
    password_hash TEXT,
    oidc_subject  TEXT    UNIQUE,
    disabled      INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT    NOT NULL,
    expires_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS finding_events (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL,
    scenario_id  INTEGER,
    failure_mode TEXT    NOT NULL,
    from_state   TEXT,
    to_state     TEXT    NOT NULL,
    scan_id      INTEGER,
    actor        TEXT,
    note         TEXT,
    at           TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS imported_findings (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL,
    import_id    TEXT    NOT NULL,
    tool         TEXT    NOT NULL,
    dedupe_key   TEXT    NOT NULL,
    finding_json TEXT    NOT NULL,
    status       TEXT    NOT NULL DEFAULT 'pending',
    used_scan_id INTEGER,
    created_at   TEXT    NOT NULL,
    UNIQUE (workspace_id, dedupe_key)
);

CREATE TABLE IF NOT EXISTS api_tokens (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    token_hash   TEXT    NOT NULL UNIQUE,
    hint         TEXT    NOT NULL,
    created_by   TEXT,
    created_at   TEXT    NOT NULL,
    last_used_at TEXT,
    revoked      INTEGER NOT NULL DEFAULT 0,
    scope_repo   TEXT
);

CREATE TABLE IF NOT EXISTS pr_check_config (
    project_id    INTEGER PRIMARY KEY,
    enabled       INTEGER NOT NULL DEFAULT 1,
    fail_severity INTEGER NOT NULL DEFAULT 9,
    budget_usd    REAL    NOT NULL DEFAULT 1.0,
    updated_at    TEXT
);

CREATE TABLE IF NOT EXISTS cbom_releases (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL,
    label       TEXT    NOT NULL,
    snapshot_id INTEGER,
    created_by  TEXT,
    created_at  TEXT    NOT NULL,
    cbom_json   TEXT    NOT NULL,
    UNIQUE (project_id, label)
);

CREATE TABLE IF NOT EXISTS audit_events (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ts       TEXT    NOT NULL,
    user_id  INTEGER,
    username TEXT,
    action   TEXT    NOT NULL,
    detail   TEXT
);

CREATE TABLE IF NOT EXISTS oidc_logins (
    state         TEXT PRIMARY KEY,
    nonce         TEXT NOT NULL,
    code_verifier TEXT NOT NULL,
    created_at    TEXT NOT NULL
);
"""


# ── Connection ─────────────────────────────────────────────────────────────────

_txn = threading.local()      # B-060: the open transaction of this thread, if any


def get_db() -> sqlite3.Connection:
    """Open fmea.db. The schema is brought up to date once per process by memory/migrations.py (B-062), not on every connection.
    Inside transaction() every call shares one connection."""
    if getattr(_txn, "conn", None) is not None:
        return _txn.conn
    ensure_schema()
    conn = sqlite3.connect(str(_DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_schema() -> None:
    migrations.ensure_schema(_DB_PATH, MIGRATIONS)


_BASELINE_ALTERS = (
    "ALTER TABLE telemetry ADD COLUMN run_id TEXT",
    "ALTER TABLE telemetry ADD COLUMN cost_usd REAL DEFAULT 0",
    "ALTER TABLE scenarios ADD COLUMN embed_model TEXT",
    "ALTER TABLE adjustments ADD COLUMN source TEXT DEFAULT 'manual'",
    "ALTER TABLE adjustments ADD COLUMN flagged INTEGER DEFAULT 0",
    "ALTER TABLE adjustments ADD COLUMN adjusted_by TEXT",
    "ALTER TABLE scenarios ADD COLUMN identity_key TEXT",
    "ALTER TABLE scenarios ADD COLUMN state TEXT DEFAULT 'confirmed'",     # B-031: existing rows count as confirmed
    "ALTER TABLE scenarios ADD COLUMN state_scan_id INTEGER",
    "ALTER TABLE scenarios ADD COLUMN state_changed_at TEXT",
    "ALTER TABLE projects ADD COLUMN customer_learning INTEGER DEFAULT 1",   # B-092: learning memory on, projects opt out
    "ALTER TABLE chat_proposals ADD COLUMN decided_by TEXT",
    "ALTER TABLE scenarios ADD COLUMN finding_id TEXT",                   # B-061 (ADR-041)
    "ALTER TABLE adjustments ADD COLUMN finding_id TEXT",
    "ALTER TABLE finding_events ADD COLUMN finding_id TEXT",
    "ALTER TABLE chat_proposals ADD COLUMN finding_id TEXT",
)


def _migrate_1_baseline(conn: sqlite3.Connection) -> None:
    """Everything that existed before versioning (B-062): the tables, the columns added since, and the scenarios rebuild.
    Every step is idempotent, so a database of any earlier release (version 0) ends up the same as a new one."""
    conn.executescript(_DDL)
    for sql in _BASELINE_ALTERS:
        try:
            conn.execute(sql)
        except sqlite3.OperationalError:
            pass  # column already exists
    _rebuild_scenarios(conn)


def _migrate_2_job_and_spend_tables(conn: sqlite3.Connection) -> None:
    """scan_jobs (B-060) and spend_log (B-063), which began as self-creating tables in their own modules."""
    from memory import scan_jobs, spend_log
    conn.execute(scan_jobs._DDL)
    conn.execute(spend_log._DDL)


def _migrate_3_project_crypto_policy(conn: sqlite3.Connection) -> None:
    """B-080 phase 2b: the project's cryptographic policy (JSON, NULL = no policy). Guarded: a database written by the build
    that added it before versioning already has the column."""
    try:
        conn.execute("ALTER TABLE projects ADD COLUMN crypto_policy TEXT")
    except sqlite3.OperationalError as exc:
        if "duplicate column" not in str(exc).lower():
            raise


_INVENTORY_DDL = """
CREATE TABLE IF NOT EXISTS inventory_entries (
    portfolio_id INTEGER NOT NULL,
    uri          TEXT    NOT NULL,
    type         TEXT    NOT NULL,
    label        TEXT    NOT NULL,
    external_id  TEXT    NOT NULL,
    repo         TEXT,
    path         TEXT,
    batch        TEXT    NOT NULL,
    imported_at  TEXT    NOT NULL,
    PRIMARY KEY (portfolio_id, uri)
);

CREATE TABLE IF NOT EXISTS inventory_rejections (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_id INTEGER NOT NULL,
    batch        TEXT    NOT NULL,
    row          INTEGER NOT NULL,
    item_id      TEXT,
    reason       TEXT    NOT NULL,
    imported_at  TEXT    NOT NULL
);
"""


def _migrate_4_inventory_tables(conn: sqlite3.Connection) -> None:
    """B-088: the customer's asset inventory (per portfolio) and the log of rows that were rejected."""
    for statement in _INVENTORY_DDL.split(";\n"):         # one statement at a time: a migration runs inside its own transaction
        if statement.strip():
            conn.execute(statement)


def _migrate_5_project_membership(conn: sqlite3.Connection) -> None:
    """B-064 (ADR-027 amendment): who belongs to which project, the link from a workspace to its project, who created a
    workspace that has no project, and a list of repositories per CI token. Every existing user becomes a member of every
    existing project, so nothing disappears on upgrade."""
    conn.execute("""CREATE TABLE IF NOT EXISTS project_members (
        project_id INTEGER NOT NULL,
        user_id    INTEGER NOT NULL,
        role       TEXT    NOT NULL,
        created_at TEXT    NOT NULL,
        PRIMARY KEY (project_id, user_id)
    )""")
    for sql in ("ALTER TABLE workspaces ADD COLUMN project_id INTEGER", "ALTER TABLE workspaces ADD COLUMN created_by INTEGER",
                "ALTER TABLE api_tokens ADD COLUMN scope_repos TEXT"):
        try:
            conn.execute(sql)
        except sqlite3.OperationalError as exc:
            if "duplicate column" not in str(exc).lower():
                raise
    conn.execute("UPDATE workspaces SET project_id = (SELECT pr.id FROM projects pr JOIN portfolios po ON po.id = pr.portfolio_id"
                 " WHERE po.name = workspaces.customer AND pr.name = workspaces.project ORDER BY pr.id LIMIT 1) WHERE project_id IS NULL")
    conn.execute("UPDATE api_tokens SET scope_repos = json_array(scope_repo) WHERE scope_repo IS NOT NULL AND scope_repos IS NULL")
    conn.execute("INSERT OR IGNORE INTO project_members (project_id, user_id, role, created_at)"
                 " SELECT p.id, u.id, 'member', ? FROM projects p CROSS JOIN users u", (datetime.now().isoformat(),))


def _migrate_6_scan_checkpoints(conn: sqlite3.Connection) -> None:
    """B-071 (ADR-043): run state a failed scan resumes from, and the job fields that say so."""
    for sql in ("ALTER TABLE scan_jobs ADD COLUMN attempt INTEGER DEFAULT 1",
                "ALTER TABLE scan_jobs ADD COLUMN resumed_from_stage TEXT",
                "ALTER TABLE scan_jobs ADD COLUMN run_json TEXT"):
        conn.execute(sql)
    conn.execute("""CREATE TABLE scan_checkpoints (
        job_id      INTEGER NOT NULL,
        stage       TEXT    NOT NULL,
        key         TEXT    NOT NULL,
        output_json TEXT    NOT NULL,
        created_at  TEXT    NOT NULL,
        PRIMARY KEY (job_id, stage, key)
    )""")


def _migrate_7_budget_warnings_and_estimate(conn: sqlite3.Connection) -> None:
    """B-097 (ADR-044): the warnings a job announced and the raw estimate it started with (the calibration of later estimates)."""
    conn.execute("ALTER TABLE scan_jobs ADD COLUMN budget_warnings TEXT")
    conn.execute("ALTER TABLE scan_jobs ADD COLUMN estimate_usd REAL")


def _migrate_8_pr_check_time_budget(conn: sqlite3.Connection) -> None:
    """B-075: the wall-clock budget of a pull-request check, per project like its USD budget."""
    conn.execute("ALTER TABLE pr_check_config ADD COLUMN time_budget_s INTEGER DEFAULT 300")


def _migrate_9_agent_trace(conn: sqlite3.Connection) -> None:
    """B-098 (ADR-045): the agent decision trace, one span per stage per scan and small events for decisions."""
    from memory import trace_store
    for statement in trace_store._DDL.split(";"):                 # one at a time: executescript would end the migration's transaction
        if statement.strip():
            conn.execute(statement)


def _migrate_10_agent_scores(conn: sqlite3.Connection) -> None:
    """B-098 phase 2 (ADR-045): per-agent scores and fixture eval runs."""
    from memory import agent_score_store
    for statement in agent_score_store._DDL.split(";"):
        if statement.strip():
            conn.execute(statement)


def _migrate_11_outcome_events(conn: sqlite3.Connection) -> None:
    """B-068 (ADR-046): one event per human or lifecycle decision about a finding. Nothing is backfilled."""
    from memory import outcome_store
    for statement in outcome_store._DDL.split(";"):
        if statement.strip():
            conn.execute(statement)


MIGRATIONS = [
    migrations.Migration(1, "baseline schema", _migrate_1_baseline, atomic=False),     # manages its own transaction (the scenarios rebuild)
    migrations.Migration(2, "scan_jobs and spend_log tables", _migrate_2_job_and_spend_tables),
    migrations.Migration(3, "projects.crypto_policy", _migrate_3_project_crypto_policy),
    migrations.Migration(4, "inventory_entries and inventory_rejections", _migrate_4_inventory_tables),
    migrations.Migration(5, "project membership, workspace-to-project link, token repository lists", _migrate_5_project_membership),
    migrations.Migration(6, "scan_checkpoints and the job's attempt, resumed_from_stage and run_json", _migrate_6_scan_checkpoints),
    migrations.Migration(7, "scan_jobs.budget_warnings and estimate_usd", _migrate_7_budget_warnings_and_estimate),
    migrations.Migration(8, "pr_check_config.time_budget_s", _migrate_8_pr_check_time_budget),
    migrations.Migration(9, "trace_spans and trace_events", _migrate_9_agent_trace),
    migrations.Migration(10, "agent_scores and eval_runs", _migrate_10_agent_scores),
    migrations.Migration(11, "outcome_events", _migrate_11_outcome_events),
]


_DDL_SCENARIOS_NEW = """CREATE TABLE scenarios_new (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id      INTEGER NOT NULL REFERENCES workspaces(id),
    first_fingerprint TEXT    NOT NULL,
    failure_mode      TEXT    NOT NULL,
    attack_chain_json TEXT,
    severity          INTEGER,
    occurrence        INTEGER,
    detection         INTEGER,
    rpn               INTEGER,
    embedding         BLOB,
    created_at        TEXT    NOT NULL,
    embed_model       TEXT,
    identity_key      TEXT,
    state             TEXT DEFAULT 'confirmed',
    state_scan_id     INTEGER,
    state_changed_at  TEXT,
    finding_id        TEXT NOT NULL,
    UNIQUE(workspace_id, finding_id)
)"""

_SCENARIO_COLUMNS = ("id, workspace_id, first_fingerprint, failure_mode, attack_chain_json, severity, occurrence, detection, rpn,"
                     " embedding, created_at, embed_model, identity_key, state, state_scan_id, state_changed_at, finding_id")


def _rebuild_scenarios(conn: sqlite3.Connection) -> None:
    """B-061 (ADR-041, correction A): replace UNIQUE(workspace_id, failure_mode) by UNIQUE(workspace_id, finding_id).
    SQLite cannot drop a table constraint, so the table is rebuilt once, in one transaction: new table, rows copied with
    their finding id minted (in row order, so same-name rows get stable ids), old table dropped, new one renamed, then the
    child tables get the id of the finding they name. Runs only while the old constraint is still there. B-062 will
    turn this into a numbered migration."""
    def old_shape() -> bool:
        row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='scenarios'").fetchone()
        return row is not None and "UNIQUE(workspace_id, failure_mode)" in re.sub(r"\s+", " ", row["sql"] or "")
    if not old_shape():
        return
    from core.findings import finding_id_for
    conn.execute("BEGIN IMMEDIATE")
    try:
        if not old_shape():                      # another connection rebuilt it while this one waited for the write lock
            conn.execute("ROLLBACK")
            return
        conn.execute("DROP TABLE IF EXISTS scenarios_new")
        conn.execute(_DDL_SCENARIOS_NEW)
        taken: dict[int, set[str]] = {}
        for r in conn.execute("SELECT * FROM scenarios ORDER BY id").fetchall():
            fid = r["finding_id"] or finding_id_for(r["workspace_id"], r["identity_key"] or " ".join(r["failure_mode"].lower().split()),
                                                    taken.setdefault(r["workspace_id"], set()))
            taken.setdefault(r["workspace_id"], set()).add(fid)
            conn.execute(f"INSERT INTO scenarios_new ({_SCENARIO_COLUMNS}) VALUES ({','.join('?' * 17)})",
                         [fid if c.strip() == "finding_id" else r[c.strip()] for c in _SCENARIO_COLUMNS.split(",")])
        conn.execute("DROP TABLE scenarios")
        conn.execute("ALTER TABLE scenarios_new RENAME TO scenarios")
        by_name = ("(SELECT s.finding_id FROM scenarios s WHERE s.workspace_id={ws} AND s.failure_mode={t}.failure_mode"
                   " ORDER BY s.id LIMIT 1)")
        conn.execute("UPDATE adjustments SET finding_id=" + by_name.format(ws="adjustments.workspace_id", t="adjustments")
                     + " WHERE finding_id IS NULL")
        conn.execute("UPDATE finding_events SET finding_id=COALESCE((SELECT s.finding_id FROM scenarios s WHERE s.id=finding_events.scenario_id),"
                     + by_name.format(ws="finding_events.workspace_id", t="finding_events") + ") WHERE finding_id IS NULL")
        conn.execute("UPDATE chat_proposals SET finding_id=" + by_name.format(
            ws="(SELECT workspace_id FROM chat_threads c WHERE c.id=chat_proposals.thread_id)", t="chat_proposals")
            + " WHERE finding_id IS NULL")
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


# ── Workspaces ─────────────────────────────────────────────────────────────────

def upsert_workspace(ws, created_by: int | None = None) -> int:
    """
    Insert workspace if not present (keyed on customer+project), link it to its project (B-064) and record who created it.
    Returns workspace_id (int).
    """
    with _lock:
        conn = get_db()
        try:
            conn.execute(
                """
                INSERT OR IGNORE INTO workspaces
                    (customer, project, function, business_tier, user_type,
                     business_context, customer_learning, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ws.customer,
                    ws.project,
                    getattr(ws, "function", None),
                    getattr(ws, "business_tier", None),
                    getattr(ws, "user_type", None),
                    getattr(ws, "business_context", None),
                    int(getattr(ws, "customer_learning", True)),
                    datetime.now().isoformat(),
                ),
            )
            conn.execute(                                 # B-064: the project this workspace belongs to, by name, until it has one
                "UPDATE workspaces SET project_id = (SELECT pr.id FROM projects pr JOIN portfolios po ON po.id = pr.portfolio_id"
                " WHERE po.name = workspaces.customer AND pr.name = workspaces.project ORDER BY pr.id LIMIT 1)"
                " WHERE customer=? AND project=? AND project_id IS NULL", (ws.customer, ws.project))
            if created_by is not None:
                conn.execute("UPDATE workspaces SET created_by=? WHERE customer=? AND project=? AND created_by IS NULL",
                             (created_by, ws.customer, ws.project))
            conn.commit()
            row = conn.execute(
                "SELECT id FROM workspaces WHERE customer=? AND project=?",
                (ws.customer, ws.project),
            ).fetchone()
            return row["id"]
        finally:
            conn.close()


# ── Scans ──────────────────────────────────────────────────────────────────────

def save_scan(
    workspace_id: int,
    fingerprint: str,
    result_json: str,
    llm_calls: int = 0,
    cost_usd: float = 0.0,
) -> int:
    """Insert a scan row. Returns scan_id."""
    with _lock:
        conn = get_db()
        try:
            cur = conn.execute(
                """
                INSERT INTO scans
                    (workspace_id, fingerprint, timestamp, result_json, llm_calls, cost_usd)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (workspace_id, fingerprint, datetime.now().isoformat(),
                 result_json, llm_calls, cost_usd),
            )
            conn.commit()
            return cur.lastrowid  # type: ignore[return-value]
        finally:
            conn.close()


def update_scan_remediation(scan_id: int, remediation_json: str) -> None:
    """Attach remediation results to an existing scan row."""
    with _lock:
        conn = get_db()
        try:
            conn.execute(
                "UPDATE scans SET remediation_results_json=? WHERE id=?",
                (remediation_json, scan_id),
            )
            conn.commit()
        finally:
            conn.close()


def get_latest_scan(workspace_id: int, fingerprint: str) -> dict | None:
    """Return the most recent result_json dict for this workspace+fingerprint, or None."""
    conn = get_db()
    try:
        row = conn.execute(
            """
            SELECT result_json FROM scans
            WHERE workspace_id=? AND fingerprint=?
            ORDER BY timestamp DESC, id DESC LIMIT 1
            """,
            (workspace_id, fingerprint),
        ).fetchone()
        if row:
            return json.loads(row["result_json"])
        return None
    finally:
        conn.close()


def get_all_scans(workspace_id: int) -> list[dict]:
    """Return summary rows for the scan history table (no result_json)."""
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT id, fingerprint, timestamp, llm_calls, cost_usd
            FROM scans WHERE workspace_id=?
            ORDER BY timestamp DESC, id DESC
            """,
            (workspace_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ── Scenarios (registry) ───────────────────────────────────────────────────────

def upsert_scenario(
    workspace_id: int,
    fingerprint: str,
    failure_mode: str,
    attack_chain: list[str],
    severity: int,
    occurrence: int,
    detection: int,
    rpn: int,
    embedding: bytes,
    embed_model: str = "",
    identity_key: str | None = None,
    finding_id: str | None = None,
) -> str:
    """
    Insert scenario if not present (keyed on workspace_id + finding_id, B-061), as a `new` finding (B-031).
    Does NOT update on conflict — the first scan's scores are the canonical ones. A finding without an id gets one
    minted here. Returns the finding id.
    """
    with _lock:
        conn = get_db()
        try:
            if finding_id is None:
                same = conn.execute("SELECT finding_id FROM scenarios WHERE workspace_id=? AND failure_mode=?",
                                    (workspace_id, failure_mode)).fetchone()
                if same:                          # a caller with only a name never makes a second finding of it
                    return same["finding_id"]
                from core.findings import finding_id_for
                finding_id = finding_id_for(
                    workspace_id, identity_key or " ".join(failure_mode.lower().split()),
                    {r["finding_id"] for r in conn.execute("SELECT finding_id FROM scenarios WHERE workspace_id=?", (workspace_id,))})
            if identity_key and conn.execute("SELECT 1 FROM scenarios WHERE workspace_id=? AND identity_key=?",
                                             (workspace_id, identity_key)).fetchone():
                identity_key = None        # another finding already owns this quote: do not let two share an identity
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO scenarios
                    (workspace_id, first_fingerprint, failure_mode, attack_chain_json,
                     severity, occurrence, detection, rpn, embedding, embed_model, created_at,
                     identity_key, state, state_changed_at, finding_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', ?, ?)
                """,
                (
                    workspace_id,
                    fingerprint,
                    failure_mode,
                    json.dumps(attack_chain),
                    severity,
                    occurrence,
                    detection,
                    rpn,
                    embedding,
                    embed_model,
                    datetime.now().isoformat(),
                    identity_key,
                    datetime.now().isoformat(),
                    finding_id,
                ),
            )
            if cur.rowcount == 1:
                conn.execute("INSERT INTO finding_events (workspace_id, scenario_id, failure_mode, from_state, to_state,"
                             " note, at, finding_id) VALUES (?, ?, ?, NULL, 'new', 'first reported', ?, ?)",
                             (workspace_id, cur.lastrowid, failure_mode, datetime.now().isoformat(), finding_id))
            conn.commit()
            return finding_id
        finally:
            conn.close()


def get_locked_scenarios(workspace_id: int) -> list[dict]:
    """
    Return all locked scenario rows for this workspace.
    Each dict has: failure_mode, severity, occurrence, detection, rpn, embedding (bytes).
    """
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT id, failure_mode, attack_chain_json, severity, occurrence, detection, rpn, embedding, embed_model,
                   identity_key, finding_id, COALESCE(state, 'confirmed') AS state, state_scan_id, state_changed_at
            FROM scenarios WHERE workspace_id=?
            ORDER BY rpn DESC
            """,
            (workspace_id,),
        ).fetchall()
        result = []
        for r in rows:
            item = dict(r)
            # Deserialise numpy array from BLOB
            if item["embedding"]:
                item["embedding"] = np.frombuffer(item["embedding"], dtype=np.float32)
                # Rows stored before B-022 were all made by OpenAI's model
                item["embed_model"] = item["embed_model"] or "text-embedding-3-small"
            else:
                item["embedding"] = None
            if item.get("attack_chain_json"):
                item["attack_chain"] = json.loads(item["attack_chain_json"])
            else:
                item["attack_chain"] = []
            result.append(item)
        return result
    finally:
        conn.close()


def update_scenario_embedding(
    workspace_id: int, finding_id: str, embedding: bytes, embed_model: str
) -> None:
    """Replace a locked scenario's embedding (scores stay untouched)."""
    with _lock:
        conn = get_db()
        try:
            conn.execute(
                "UPDATE scenarios SET embedding=?, embed_model=? WHERE workspace_id=? AND finding_id=?",
                (embedding, embed_model, workspace_id, finding_id),
            )
            conn.commit()
        finally:
            conn.close()


from core import outcomes                       # noqa: E402  (B-068)
from memory import outcome_store           # noqa: E402


def set_scenario_state(workspace_id: int, finding_id: str, state: str, scan_id: int | None = None,
                       actor: str | None = None, note: str = "", only_if_state: str | None = None) -> bool:
    """Move a finding to a new lifecycle state and record who or which scan caused it (B-031).

    With only_if_state the move happens only if the finding is still in that state, so a scan working from an
    earlier snapshot never overwrites a decision a person made meanwhile, and two scans never both apply it."""
    with _lock:
        conn = get_db()
        try:
            row = conn.execute("SELECT id, failure_mode, COALESCE(state, 'confirmed') AS state FROM scenarios"
                               " WHERE workspace_id=? AND finding_id=?", (workspace_id, finding_id)).fetchone()
            if row is None or (only_if_state is not None and row["state"] != only_if_state):
                return False
            now = datetime.now().isoformat()
            conn.execute("UPDATE scenarios SET state=?, state_scan_id=?, state_changed_at=? WHERE id=?",
                         (state, scan_id, now, row["id"]))
            conn.execute("INSERT INTO finding_events (workspace_id, scenario_id, failure_mode, from_state, to_state,"
                         " scan_id, actor, note, at, finding_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (workspace_id, row["id"], row["failure_mode"], row["state"], state, scan_id, actor, note, now, finding_id))
            signal = outcomes.lifecycle_signal(row["state"], state, actor)             # B-068: the outcome of this decision, in the same transaction
            if signal:
                polarity, source = outcomes.SIGNALS[signal]
                outcome_store.insert(conn, workspace_id, finding_id, signal, polarity, source, actor, {}, scan_id=scan_id,
                                     trace_kind="item_created", confidence=1.0 if source == "human" else 0.5)
            conn.commit()
            return True
        finally:
            conn.close()


def set_identity_key(workspace_id: int, finding_id: str, identity_key: str) -> None:
    """Record the identity of an existing finding (rows saved before B-031 have none). Never gives two
    findings of a project the same identity."""
    with _lock:
        conn = get_db()
        try:
            conn.execute("UPDATE scenarios SET identity_key=? WHERE workspace_id=? AND finding_id=?"
                         " AND identity_key IS NULL AND NOT EXISTS"
                         " (SELECT 1 FROM scenarios WHERE workspace_id=? AND identity_key=?)",
                         (identity_key, workspace_id, finding_id, workspace_id, identity_key))
            conn.commit()
        finally:
            conn.close()


def list_finding_events(workspace_id: int, limit: int = 500) -> list[dict]:
    """State history of a project's findings, oldest first."""
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT failure_mode, finding_id, from_state, to_state, scan_id, actor, note, at FROM finding_events"
            " WHERE workspace_id=? ORDER BY id DESC LIMIT ?", (workspace_id, limit)).fetchall()
        return [dict(r) for r in reversed(rows)]
    finally:
        conn.close()


def delete_scenarios(workspace_id: int) -> None:
    """Wipe all locked scenarios for this workspace (user-triggered unlock)."""
    with _lock:
        conn = get_db()
        try:
            now = datetime.now().isoformat()
            conn.execute("INSERT INTO finding_events (workspace_id, scenario_id, failure_mode, from_state, to_state, note, at, finding_id)"
                         " SELECT workspace_id, id, failure_mode, COALESCE(state, 'confirmed'), 'removed', 'unlocked', ?, finding_id"
                         " FROM scenarios WHERE workspace_id=?", (now, workspace_id))
            conn.execute("DELETE FROM scenarios WHERE workspace_id=?", (workspace_id,))
            conn.commit()
        finally:
            conn.close()


def delete_scenario(workspace_id: int, finding_id: str) -> bool:
    """Unlock one scenario (its locked scores are dropped; the next scan re-scores it).
    Returns True if a locked scenario was removed."""
    with _lock:
        conn = get_db()
        try:
            conn.execute("INSERT INTO finding_events (workspace_id, scenario_id, failure_mode, from_state, to_state, note, at, finding_id)"
                         " SELECT workspace_id, id, failure_mode, COALESCE(state, 'confirmed'), 'removed', 'unlocked', ?, finding_id"
                         " FROM scenarios WHERE workspace_id=? AND finding_id=?",
                         (datetime.now().isoformat(), workspace_id, finding_id))
            cur = conn.execute(
                "DELETE FROM scenarios WHERE workspace_id=? AND finding_id=?",
                (workspace_id, finding_id),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def scenario_count(workspace_id: int) -> int:
    """Return number of locked scenarios for this workspace."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM scenarios WHERE workspace_id=?",
            (workspace_id,),
        ).fetchone()
        return row["cnt"] if row else 0
    finally:
        conn.close()


# ── Eval history ───────────────────────────────────────────────────────────────

def save_eval(
    workspace_id: int | None,
    scan_id: int | None,
    eval_dict: dict[str, Any],
) -> None:
    """Persist a pipeline eval result."""
    agent_scores = {
        k: v for k, v in eval_dict.items()
        if isinstance(v, (int, float)) and k not in ("overall_score", "llm_calls")
    }
    with _lock:
        conn = get_db()
        try:
            conn.execute(
                """
                INSERT INTO eval_history
                    (workspace_id, scan_id, timestamp, overall_passed,
                     overall_score, agent_scores_json, llm_calls)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    workspace_id,
                    scan_id,
                    datetime.now().isoformat(),
                    int(eval_dict.get("overall_passed", False)),
                    eval_dict.get("overall_score", 0.0),
                    json.dumps(agent_scores),
                    eval_dict.get("llm_calls", 0),
                ),
            )
            conn.commit()
        finally:
            conn.close()


def get_eval_history(workspace_id: int, n: int = 20) -> list[dict]:
    """Return last N eval history rows for this workspace."""
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT id, scan_id, timestamp, overall_passed, overall_score,
                   agent_scores_json, llm_calls
            FROM eval_history WHERE workspace_id=?
            ORDER BY timestamp DESC, id DESC LIMIT ?
            """,
            (workspace_id, n),
        ).fetchall()
        result = []
        for r in rows:
            item = dict(r)
            if item.get("agent_scores_json"):
                item["agent_scores"] = json.loads(item["agent_scores_json"])
            else:
                item["agent_scores"] = {}
            result.append(item)
        return result
    finally:
        conn.close()


# ── Telemetry ──────────────────────────────────────────────────────────────────

def save_telemetry_span(
    run_id: str | None,
    scan_id: int | None,
    workspace_id: int | None,
    agent: str,
    duration_ms: float,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    error: str | None = None,
    cost_usd: float = 0.0,
) -> None:
    """Record one agent execution span. Non-blocking best-effort — silently ignored on failure."""
    with _lock:
        conn = get_db()
        try:
            conn.execute(
                """
                INSERT INTO telemetry
                    (run_id, scan_id, workspace_id, agent, duration_ms,
                     prompt_tokens, completion_tokens, error, cost_usd, ts)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (run_id, scan_id, workspace_id, agent, duration_ms,
                 prompt_tokens, completion_tokens, error, cost_usd,
                 datetime.now().isoformat()),
            )
            conn.commit()
        finally:
            conn.close()


# ── Score adjustments (L2 memory) ─────────────────────────────────────────────

def save_adjustment(
    workspace_id: int,
    failure_mode: str,
    new_s: int,
    new_o: int,
    new_d: int,
    justification: str,
    source: str = "manual",
    adjusted_by: str | None = None,
    finding_id: str | None = None,
) -> int:
    """Persist a score adjustment (source: "manual" or "chat"). Returns adjustment id.

    An adjustment that takes a Severity >= 9 scenario below 9 is flagged for the audit trail (B-034)."""
    new_rpn = new_s * new_o * new_d
    finding_id = finding_id or _only_finding_id(workspace_id, failure_mode)
    current = get_current_severity(workspace_id, finding_id)
    flagged = int(current is not None and lowers_catastrophic_severity(current, new_s))
    with _lock:
        conn = get_db()
        try:
            cur = conn.execute(
                """
                INSERT INTO adjustments
                    (workspace_id, failure_mode, new_s, new_o, new_d, new_rpn, justification, created_at,
                     source, flagged, adjusted_by, finding_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (workspace_id, failure_mode, new_s, new_o, new_d, new_rpn,
                 justification, datetime.now().isoformat(), source or "manual", flagged, adjusted_by, finding_id),
            )
            if finding_id:                                           # B-068: a person's score decision, against the score the actuary gave
                base = _score_before_adjustment(conn, workspace_id, finding_id)
                if base is not None:
                    bs, bo, bd = base
                    signal = "score_kept" if (bs, bo, bd) == (new_s, new_o, new_d) else "score_raised" if new_rpn > bs * bo * bd else "score_lowered"
                    outcome_store.insert(conn, workspace_id, finding_id, signal, outcomes.SIGNALS[signal][0], "human", adjusted_by,
                                         outcomes.detail(severity=new_s, occurrence=new_o, detection=new_d, rpn=new_rpn, from_severity=bs,
                                                         from_occurrence=bo, from_detection=bd, from_rpn=bs * bo * bd),
                                         agent="actuary", trace_kind="score_set")
            conn.commit()
            return cur.lastrowid  # type: ignore[return-value]
        finally:
            conn.close()


def _score_before_adjustment(conn, workspace_id: int, finding_id: str) -> tuple[int, int, int] | None:
    """The score a person's adjustment is measured against: what the actuary recorded in the trace, else the registry's scores."""
    row = conn.execute("SELECT detail FROM trace_events WHERE workspace_id=? AND finding_id=? AND kind='score_set' ORDER BY id DESC LIMIT 1",
                       (workspace_id, finding_id)).fetchone()
    if row and row[0]:
        d = json.loads(row[0])
        if all(k in d for k in ("severity", "occurrence", "detection")):
            return d["severity"], d["occurrence"], d["detection"]
    row = conn.execute("SELECT severity, occurrence, detection FROM scenarios WHERE workspace_id=? AND finding_id=?", (workspace_id, finding_id)).fetchone()
    return (row[0], row[1], row[2]) if row else None


def _only_finding_id(workspace_id: int, failure_mode: str) -> str | None:
    """The id of the one finding with this name, for a caller that has only the name (never guessed when two share it)."""
    conn = get_db()
    try:
        rows = conn.execute("SELECT finding_id FROM scenarios WHERE workspace_id=? AND failure_mode=?",
                            (workspace_id, failure_mode)).fetchall()
        return rows[0]["finding_id"] if len(rows) == 1 else None
    finally:
        conn.close()


def get_adjustments(workspace_id: int) -> list[dict]:
    """Return all score adjustments for this workspace, most recent first."""
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT id, failure_mode, finding_id, new_s, new_o, new_d, new_rpn, justification, created_at,
                   COALESCE(source, 'manual') AS source, COALESCE(flagged, 0) AS flagged, adjusted_by
            FROM adjustments WHERE workspace_id=?
            ORDER BY created_at DESC, id DESC
            """,
            (workspace_id,),
        ).fetchall()
        return [{**dict(r), "flagged": bool(r["flagged"])} for r in rows]
    finally:
        conn.close()


def get_current_severity(workspace_id: int, finding_id: str) -> int | None:
    """Severity in force for a scenario: the latest adjustment, else its registry score, else None."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT new_s FROM adjustments WHERE workspace_id=? AND finding_id=? "
            "ORDER BY created_at DESC, id DESC LIMIT 1", (workspace_id, finding_id)).fetchone()
        if row is None:
            row = conn.execute(
                "SELECT severity AS new_s FROM scenarios WHERE workspace_id=? AND finding_id=?",
                (workspace_id, finding_id)).fetchone()
        return int(row["new_s"]) if row else None
    finally:
        conn.close()


# ── Results chat (B-025) ──────────────────────────────────────────────────────

def save_scan_snapshot(
    workspace_id: int,
    scan_id: int | None,
    fingerprint: str,
    findings: dict,
    files: dict[str, str],
) -> int:
    """Persist a scan's full findings and source files. Upserts on (workspace, fingerprint)."""
    with _lock:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT id FROM scan_snapshots WHERE workspace_id=? AND fingerprint=?",
                (workspace_id, fingerprint),
            ).fetchone()
            now = datetime.now().isoformat()
            findings_json = json.dumps(findings, default=str)
            if row:
                snapshot_id = row["id"]
                conn.execute(
                    "UPDATE scan_snapshots SET scan_id=?, findings_json=?, created_at=? WHERE id=?",
                    (scan_id, findings_json, now, snapshot_id),
                )
                conn.execute("DELETE FROM scan_sources WHERE snapshot_id=?", (snapshot_id,))
            else:
                cur = conn.execute(
                    """INSERT INTO scan_snapshots
                           (workspace_id, scan_id, fingerprint, findings_json, created_at)
                       VALUES (?, ?, ?, ?, ?)""",
                    (workspace_id, scan_id, fingerprint, findings_json, now),
                )
                snapshot_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO scan_sources (snapshot_id, path, content) VALUES (?, ?, ?)",
                [(snapshot_id, path, content) for path, content in files.items()],
            )
            conn.commit()
            return snapshot_id  # type: ignore[return-value]
        finally:
            conn.close()


def get_project_scan(project_id: int) -> dict | None:
    """Latest stored scan of a project, in the shape the UI keeps per project (B-015), or None."""
    conn = get_db()
    try:
        row = conn.execute(
            """SELECT w.id AS workspace_id, pr.repo_url AS repo_url
               FROM projects pr JOIN portfolios po ON po.id = pr.portfolio_id
               JOIN workspaces w ON w.customer = po.name AND w.project = pr.name
               WHERE pr.id = ?""",
            (project_id,),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return None
    snap = get_latest_snapshot(row["workspace_id"])
    if not snap:
        return None
    result = snap["findings"]
    risks = result.get("risks") or []
    new = result.get("new_scenarios") or []
    return {
        "scanId": snap["scan_id"], "repoUrl": row["repo_url"], "timestamp": snap["created_at"],
        "risk_count": len(risks), "max_rpn": max((r.get("rpn", 0) for r in risks), default=0),
        "from_cache": bool(result.get("from_cache", False)),
        "registry_locked": bool(result.get("registry_locked", False)),
        "locked_count": len(risks) - len(new), "workspace_id": row["workspace_id"], "result": result,
    }


def project_exists(project_id: int) -> bool:
    conn = get_db()
    try:
        return conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone() is not None
    finally:
        conn.close()


def find_project_by_repo(owner: str, repo: str) -> dict | None:
    """The project whose repository is github.com/owner/repo (case-insensitive), with its workspace id if it has one."""
    wanted = f"{owner}/{repo}".lower().removesuffix(".git")
    conn = get_db()
    try:
        rows = conn.execute(
            """SELECT pr.id, pr.name, pr.repo_url, pr.business_tier, pr.user_type, po.name AS portfolio_name,
                      (SELECT w.id FROM workspaces w WHERE w.customer = po.name AND w.project = pr.name) AS workspace_id
               FROM projects pr JOIN portfolios po ON po.id = pr.portfolio_id WHERE pr.repo_url IS NOT NULL""").fetchall()
    finally:
        conn.close()
    for r in rows:
        url = (r["repo_url"] or "").strip().rstrip("/").lower().removesuffix(".git")
        for prefix in ("https://github.com/", "http://github.com/"):
            if url.startswith(prefix) and url[len(prefix):].split("/tree/")[0] == wanted:
                return dict(r)
    return None


def get_pr_check_config(project_id: int) -> dict:
    """Pull-request check settings of a project; defaults when none were saved (B-012)."""
    conn = get_db()
    try:
        row = conn.execute("SELECT enabled, fail_severity, budget_usd, time_budget_s FROM pr_check_config WHERE project_id=?",
                           (project_id,)).fetchone()
    finally:
        conn.close()
    return {"enabled": bool(row["enabled"]), "fail_severity": row["fail_severity"], "budget_usd": row["budget_usd"],
            "time_budget_s": row["time_budget_s"] or 300} \
        if row else {"enabled": True, "fail_severity": 9, "budget_usd": 1.0, "time_budget_s": 300}


def set_pr_check_config(project_id: int, enabled: bool | None = None, fail_severity: int | None = None,
                        budget_usd: float | None = None, time_budget_s: int | None = None) -> dict:
    current = get_pr_check_config(project_id)
    new = {"enabled": current["enabled"] if enabled is None else enabled,
           "fail_severity": current["fail_severity"] if fail_severity is None else fail_severity,
           "budget_usd": current["budget_usd"] if budget_usd is None else budget_usd,
           "time_budget_s": current["time_budget_s"] if time_budget_s is None else time_budget_s}
    with _lock:
        conn = get_db()
        try:
            conn.execute("INSERT INTO pr_check_config (project_id, enabled, fail_severity, budget_usd, time_budget_s, updated_at)"
                         " VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(project_id) DO UPDATE SET enabled=excluded.enabled,"
                         " fail_severity=excluded.fail_severity, budget_usd=excluded.budget_usd, time_budget_s=excluded.time_budget_s,"
                         " updated_at=excluded.updated_at",
                         (project_id, int(new["enabled"]), new["fail_severity"], new["budget_usd"], new["time_budget_s"], datetime.now().isoformat()))
            conn.commit()
        finally:
            conn.close()
    return new


def purge_expired_sources(days: int) -> int:
    """Delete scanned source files of snapshots older than *days* (B-042). Findings are kept. Returns files deleted."""
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    with _lock:
        conn = get_db()
        try:
            cur = conn.execute(
                "DELETE FROM scan_sources WHERE snapshot_id IN (SELECT id FROM scan_snapshots WHERE created_at < ?)",
                (cutoff,),
            )
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()


def delete_sources_for_workspace(workspace_id: int) -> int:
    """Delete every stored source file of a project (B-042). Returns files deleted."""
    with _lock:
        conn = get_db()
        try:
            cur = conn.execute(
                "DELETE FROM scan_sources WHERE snapshot_id IN (SELECT id FROM scan_snapshots WHERE workspace_id=?)",
                (workspace_id,),
            )
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()


def workspace_exists(workspace_id: int) -> bool:
    conn = get_db()
    try:
        return conn.execute("SELECT 1 FROM workspaces WHERE id=?", (workspace_id,)).fetchone() is not None
    finally:
        conn.close()


def _with_finding_ids(workspace_id: int, findings: dict) -> dict:
    """B-061 (ADR-041): a stored scan with `finding_id` on every finding and child record. Scans stored before ids existed get
    the id of the registry row they match, else the one the registry backfill would mint, on every read; nothing is rewritten."""
    from core.findings import ensure_finding_ids
    return ensure_finding_ids(workspace_id, findings, get_locked_scenarios(workspace_id))


def get_latest_snapshot(workspace_id: int) -> dict | None:
    """Most recent snapshot for a project: {id, scan_id, fingerprint, findings, created_at}."""
    conn = get_db()
    try:
        row = conn.execute(
            """SELECT id, scan_id, fingerprint, findings_json, created_at FROM scan_snapshots
               WHERE workspace_id=? ORDER BY created_at DESC, id DESC LIMIT 1""",
            (workspace_id,),
        ).fetchone()
        if not row:
            return None
        from core.priority import refresh_bands
        item = dict(row)
        # every reader (UI, chat, PR check, SARIF export) sees today's bands for scans stored before them (B-048)
        item["findings"] = _with_finding_ids(workspace_id, refresh_bands(json.loads(item.pop("findings_json"))))
        return item
    finally:
        conn.close()


def get_snapshot_for_scan(workspace_id: int, scan_id: int) -> dict | None:
    """The stored snapshot of one saved scan of one project: {id, findings}. None when there is no exact match (B-056)."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, findings_json FROM scan_snapshots WHERE workspace_id=? AND scan_id=? ORDER BY id DESC LIMIT 1",
            (workspace_id, scan_id),
        ).fetchone()
        return {"id": row["id"], "findings": _with_finding_ids(workspace_id, json.loads(row["findings_json"]))} if row else None
    finally:
        conn.close()


def add_imported_findings(workspace_id: int, import_id: str, tool: str, items: list[tuple[str, dict]]) -> tuple[int, int]:
    """Store parsed SARIF results for a project. Returns (added, duplicates).

    A file is the tool's current report: results of the same tool that are not in it any more are superseded, so
    the next scan no longer expects them (and so can mark them fix candidates); results that come back are
    reactivated. A result already active is a duplicate (B-045)."""
    keys = {k for k, _ in items}
    added = 0
    with _lock:
        conn = get_db()
        try:
            for row in conn.execute("SELECT id, dedupe_key FROM imported_findings WHERE workspace_id=? AND tool=? AND status!='superseded'",
                                    (workspace_id, tool)).fetchall():
                if row["dedupe_key"] not in keys:
                    conn.execute("UPDATE imported_findings SET status='superseded' WHERE id=?", (row["id"],))
            for key, finding in items:
                row = conn.execute("SELECT id, status, used_scan_id FROM imported_findings WHERE workspace_id=? AND dedupe_key=?",
                                   (workspace_id, key)).fetchone()
                payload = json.dumps(finding, default=str)
                if row is None:
                    conn.execute(
                        """INSERT INTO imported_findings (workspace_id, import_id, tool, dedupe_key, finding_json, created_at)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (workspace_id, import_id, tool, key, payload, datetime.now().isoformat()))
                    added += 1
                elif row["status"] == "superseded":
                    conn.execute("UPDATE imported_findings SET status=?, finding_json=?, import_id=? WHERE id=?",
                                 ("used" if row["used_scan_id"] else "pending", payload, import_id, row["id"]))
                    added += 1
            conn.commit()
        finally:
            conn.close()
    return added, len(items) - added


def active_imported_findings(workspace_id: int) -> list[dict]:
    """Imports every scan of the project must carry: new ones (pending) and ones already scored (used), not superseded."""
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, tool, status, finding_json FROM imported_findings WHERE workspace_id=? AND status!='superseded' ORDER BY id",
            (workspace_id,)).fetchall()
        return [{"id": r["id"], "tool": r["tool"], "status": r["status"], "finding": json.loads(r["finding_json"])} for r in rows]
    finally:
        conn.close()


def find_workspace_id(customer: str, project: str) -> int | None:
    """The project's id if it exists; unlike upsert_workspace it never creates one."""
    conn = get_db()
    try:
        row = conn.execute("SELECT id FROM workspaces WHERE customer=? AND project=?", (customer, project)).fetchone()
        return row["id"] if row else None
    finally:
        conn.close()


def pending_imported_findings(workspace_id: int) -> list[dict]:
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, tool, finding_json FROM imported_findings WHERE workspace_id=? AND status='pending' ORDER BY id",
            (workspace_id,),
        ).fetchall()
        return [{"id": r["id"], "tool": r["tool"], "finding": json.loads(r["finding_json"])} for r in rows]
    finally:
        conn.close()


def mark_imported_used(ids: list[int], scan_id: int | None) -> None:
    if not ids:
        return
    with _lock:
        conn = get_db()
        try:
            conn.execute(
                f"UPDATE imported_findings SET status='used', used_scan_id=? WHERE id IN ({','.join('?' * len(ids))})",
                (scan_id, *ids),
            )
            conn.commit()
        finally:
            conn.close()


def workspace_id_for_project(project_id: int) -> int | None:
    conn = get_db()
    try:
        row = conn.execute(
            """SELECT w.id AS workspace_id FROM projects pr JOIN portfolios po ON po.id = pr.portfolio_id
               JOIN workspaces w ON w.customer = po.name AND w.project = pr.name WHERE pr.id = ?""",
            (project_id,),
        ).fetchone()
        return row["workspace_id"] if row else None
    finally:
        conn.close()


def get_snapshot_files(snapshot_id: int) -> dict[str, str]:
    """Return {path: content} for a snapshot, ordered by path."""
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT path, content FROM scan_sources WHERE snapshot_id=? ORDER BY path",
            (snapshot_id,),
        ).fetchall()
        return {r["path"]: r["content"] for r in rows}
    finally:
        conn.close()


def get_or_create_chat_thread(workspace_id: int) -> dict:
    """The single chat thread of a project: {id, workspace_id, summary}."""
    with _lock:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT id, workspace_id, summary FROM chat_threads WHERE workspace_id=?",
                (workspace_id,),
            ).fetchone()
            if row:
                return dict(row)
            cur = conn.execute(
                "INSERT INTO chat_threads (workspace_id, created_at) VALUES (?, ?)",
                (workspace_id, datetime.now().isoformat()),
            )
            conn.commit()
            return {"id": cur.lastrowid, "workspace_id": workspace_id, "summary": None}
        finally:
            conn.close()


def add_chat_message(
    thread_id: int,
    message: dict,
    snapshot_id: int | None = None,
    activity: list | None = None,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    cost_usd: float = 0.0,
) -> int:
    """Append an OpenAI-format message ({"role", "content", ...}) to a thread."""
    with _lock:
        conn = get_db()
        try:
            cur = conn.execute(
                """INSERT INTO chat_messages
                       (thread_id, role, message_json, snapshot_id, activity_json,
                        prompt_tokens, completion_tokens, cost_usd, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (thread_id, message["role"], json.dumps(message, default=str), snapshot_id,
                 json.dumps(activity) if activity else None,
                 prompt_tokens, completion_tokens, cost_usd, datetime.now().isoformat()),
            )
            conn.commit()
            return cur.lastrowid  # type: ignore[return-value]
        finally:
            conn.close()


def get_chat_messages(thread_id: int, include_summarised: bool = False) -> list[dict]:
    """Messages oldest first: {id, role, message, snapshot_id, activity, tokens, cost_usd, ...}."""
    conn = get_db()
    try:
        sql = "SELECT * FROM chat_messages WHERE thread_id=?"
        if not include_summarised:
            sql += " AND summarised=0"
        rows = conn.execute(sql + " ORDER BY id", (thread_id,)).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["message"] = json.loads(item.pop("message_json"))
            item["activity"] = json.loads(item.pop("activity_json") or "[]")
            out.append(item)
        return out
    finally:
        conn.close()


def fold_chat_history(thread_id: int, up_to_message_id: int, summary: str) -> None:
    """Replace messages up to an id with a summary (they stay stored, flagged summarised)."""
    with _lock:
        conn = get_db()
        try:
            conn.execute(
                "UPDATE chat_messages SET summarised=1 WHERE thread_id=? AND id<=?",
                (thread_id, up_to_message_id),
            )
            conn.execute("UPDATE chat_threads SET summary=? WHERE id=?", (summary, thread_id))
            conn.commit()
        finally:
            conn.close()


def get_chat_totals(thread_id: int) -> dict:
    conn = get_db()
    try:
        row = conn.execute(
            """SELECT COALESCE(SUM(prompt_tokens),0) p, COALESCE(SUM(completion_tokens),0) c,
                      COALESCE(SUM(cost_usd),0) cost FROM chat_messages WHERE thread_id=?""",
            (thread_id,),
        ).fetchone()
        return {"prompt_tokens": row["p"], "completion_tokens": row["c"],
                "cost_usd": round(row["cost"], 6)}
    finally:
        conn.close()


def get_chat_thread(thread_id: int) -> dict | None:
    conn = get_db()
    try:
        row = conn.execute("SELECT id, workspace_id, summary FROM chat_threads WHERE id=?",
                           (thread_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def set_proposal_result(proposal_id: int, result: dict) -> None:
    with _lock:
        conn = get_db()
        try:
            conn.execute("UPDATE chat_proposals SET result_json=? WHERE id=?",
                         (json.dumps(result), proposal_id))
            conn.commit()
        finally:
            conn.close()


def create_proposal(thread_id: int, snapshot_id: int | None, kind: str, failure_mode: str,
                    payload: dict, reason: str, finding_id: str | None = None) -> int:
    """Record a change proposed by the chat model. Nothing is applied until the user decides."""
    with _lock:
        conn = get_db()
        try:
            cur = conn.execute(
                """INSERT INTO chat_proposals
                       (thread_id, snapshot_id, kind, failure_mode, payload_json, reason, created_at, finding_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (thread_id, snapshot_id, kind, failure_mode, json.dumps(payload), reason,
                 datetime.now().isoformat(), finding_id),
            )
            conn.commit()
            return cur.lastrowid  # type: ignore[return-value]
        finally:
            conn.close()


def _proposal_row(row) -> dict:
    item = dict(row)
    item["payload"] = json.loads(item.pop("payload_json"))
    item["result"] = json.loads(item.pop("result_json") or "null")
    return item


def get_proposal(proposal_id: int) -> dict | None:
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM chat_proposals WHERE id=?", (proposal_id,)).fetchone()
        return _proposal_row(row) if row else None
    finally:
        conn.close()


def list_proposals(thread_id: int) -> list[dict]:
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM chat_proposals WHERE thread_id=? ORDER BY id", (thread_id,)
        ).fetchall()
        return [_proposal_row(r) for r in rows]
    finally:
        conn.close()


def attach_proposals_to_message(proposal_ids: list[int], message_id: int) -> None:
    if not proposal_ids:
        return
    with _lock:
        conn = get_db()
        try:
            conn.executemany("UPDATE chat_proposals SET message_id=? WHERE id=?",
                             [(message_id, pid) for pid in proposal_ids])
            conn.commit()
        finally:
            conn.close()


def decide_proposal(proposal_id: int, new_status: str, result: dict | None = None,
                    decided_by: str | None = None) -> bool:
    """Atomically move a proposal out of 'proposed'. Returns False if it was already decided,
    which is what makes Apply / Dismiss idempotent even under concurrent clicks."""
    with _lock:
        conn = get_db()
        try:
            cur = conn.execute(
                """UPDATE chat_proposals SET status=?, result_json=?, decided_at=?, decided_by=?
                   WHERE id=? AND status='proposed'""",
                (new_status, json.dumps(result) if result is not None else None,
                 datetime.now().isoformat(), decided_by, proposal_id),
            )
            if cur.rowcount == 1 and new_status in ("applied", "dismissed"):     # B-068: a person decided a chat proposal
                row = conn.execute("SELECT p.finding_id, t.workspace_id FROM chat_proposals p JOIN chat_threads t ON t.id = p.thread_id WHERE p.id=?",
                                   (proposal_id,)).fetchone()
                if row and row[0]:
                    signal = "proposal_applied" if new_status == "applied" else "proposal_dismissed"
                    from core.checkpoints import prompt_version
                    from core.llm import get_model_name
                    outcome_store.insert(conn, row[1], row[0], signal, outcomes.SIGNALS[signal][0], "human", decided_by,
                                         outcomes.detail(proposal_id=proposal_id), agent="chat", model=get_model_name(), prompt_version=prompt_version())
            conn.commit()
            return cur.rowcount == 1
        finally:
            conn.close()


def reopen_proposal(proposal_id: int) -> None:
    """Undo a claim when applying failed, so the user can retry."""
    outcome_store.remove_proposal_event(proposal_id)
    with _lock:
        conn = get_db()
        try:
            conn.execute("UPDATE chat_proposals SET status='proposed', result_json=NULL, decided_at=NULL, decided_by=NULL WHERE id=?",
                         (proposal_id,))
            conn.commit()
        finally:
            conn.close()


# ── Portfolio / Project hierarchy (B-007) ─────────────────────────────────────

_UNSET = object()  # sentinel for "field not provided" in update_project


def create_portfolio(name: str) -> dict:
    """Insert a portfolio row. Returns {id, name, created_at}."""
    with _lock:
        conn = get_db()
        try:
            ts = datetime.now().isoformat()
            cur = conn.execute(
                "INSERT INTO portfolios (name, created_at) VALUES (?, ?)",
                (name, ts),
            )
            conn.commit()
            return {"id": cur.lastrowid, "name": name, "created_at": ts}
        finally:
            conn.close()


def list_portfolios() -> list[dict]:
    """Return all portfolios with nested projects."""
    conn = get_db()
    try:
        portfolios = [dict(r) for r in conn.execute(
            "SELECT id, name, created_at FROM portfolios ORDER BY id"
        ).fetchall()]
        projects = [dict(r) for r in conn.execute(
            "SELECT id, portfolio_id, name, repo_url, business_tier, user_type, created_at, customer_learning, crypto_policy "
            "FROM projects ORDER BY id"
        ).fetchall()]
        for pr in projects:
            pr["customer_learning"] = pr["customer_learning"] != 0
            pr["crypto_policy"] = json.loads(pr["crypto_policy"]) if pr["crypto_policy"] else None
        project_map: dict[int, list] = {p["id"]: [] for p in portfolios}
        for pr in projects:
            pid = pr["portfolio_id"]
            if pid in project_map:
                project_map[pid].append(pr)
        for p in portfolios:
            p["projects"] = project_map[p["id"]]
        return portfolios
    finally:
        conn.close()


def delete_portfolio(portfolio_id: int) -> None:
    """Delete a portfolio and its projects."""
    conn = get_db()
    try:
        _delete_traces_of_projects([r["id"] for r in conn.execute("SELECT id FROM projects WHERE portfolio_id=?", (portfolio_id,)).fetchall()])
    finally:
        conn.close()
    with _lock:
        conn = get_db()
        try:
            conn.execute("DELETE FROM projects WHERE portfolio_id=?", (portfolio_id,))
            conn.execute("DELETE FROM portfolios WHERE id=?", (portfolio_id,))
            conn.commit()
        finally:
            conn.close()


def create_project(
    portfolio_id: int,
    name: str,
    repo_url: str | None = None,
    business_tier: str = "Tier 1",
    user_type: str = "external_customers",
) -> dict:
    """Insert a project row. Returns the full project dict."""
    with _lock:
        conn = get_db()
        try:
            ts = datetime.now().isoformat()
            cur = conn.execute(
                """
                INSERT INTO projects
                    (portfolio_id, name, repo_url, business_tier, user_type, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (portfolio_id, name, repo_url, business_tier, user_type, ts),
            )
            conn.commit()
            return {
                "id": cur.lastrowid,
                "portfolio_id": portfolio_id,
                "name": name,
                "repo_url": repo_url,
                "business_tier": business_tier,
                "user_type": user_type,
                "customer_learning": True,
                "created_at": ts,
            }
        finally:
            conn.close()


def portfolio_exists(portfolio_id: int) -> bool:
    conn = get_db()
    try:
        return conn.execute("SELECT 1 FROM portfolios WHERE id=?", (portfolio_id,)).fetchone() is not None
    finally:
        conn.close()


def save_inventory(portfolio_id: int, batch: str, entries: list[dict], rejected: list[dict]) -> None:
    """Store an import (B-088): accepted entries replace those with the same URI, rejections are logged."""
    now = datetime.now().isoformat()
    with _lock:
        conn = get_db()
        try:
            for e in entries:
                conn.execute("INSERT OR REPLACE INTO inventory_entries (portfolio_id, uri, type, label, external_id, repo, path, batch, imported_at) "
                             "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (portfolio_id, e["uri"], e["type"], e["label"], e["external_id"],
                                                                     e.get("repo", ""), e.get("path", ""), batch, now))
            for r in rejected:
                conn.execute("INSERT INTO inventory_rejections (portfolio_id, batch, row, item_id, reason, imported_at) VALUES (?, ?, ?, ?, ?, ?)",
                             (portfolio_id, batch, r["row"], r.get("id", ""), r["reason"], now))
            conn.commit()
        finally:
            conn.close()


def get_inventory(portfolio_id: int) -> dict:
    conn = get_db()
    try:
        return {"entries": [dict(r) for r in conn.execute("SELECT uri, type, label, external_id, repo, path, batch, imported_at FROM inventory_entries "
                                                          "WHERE portfolio_id=? ORDER BY uri", (portfolio_id,))],
                "rejections": [dict(r) for r in conn.execute("SELECT batch, row, item_id, reason, imported_at FROM inventory_rejections "
                                                              "WHERE portfolio_id=? ORDER BY id", (portfolio_id,))]}
    finally:
        conn.close()


def crypto_policy_for_workspace(workspace_id: int) -> dict | None:
    """The crypto agility policy of the project a workspace belongs to, or None (B-080 phase 2b)."""
    conn = get_db()
    try:
        row = conn.execute("SELECT pr.crypto_policy FROM workspaces w JOIN portfolios po ON po.name = w.customer "
                           "JOIN projects pr ON pr.portfolio_id = po.id AND pr.name = w.project WHERE w.id=?", (workspace_id,)).fetchone()
    finally:
        conn.close()
    return json.loads(row["crypto_policy"]) if row and row["crypto_policy"] else None


def project_workspace(project_id: int) -> dict | None:
    """{workspace_id, project, repo_url} of a project that has a workspace (it has been scanned), else None."""
    conn = get_db()
    try:
        row = conn.execute("SELECT w.id AS workspace_id, pr.name AS project FROM projects pr JOIN portfolios po ON po.id = pr.portfolio_id "
                           "JOIN workspaces w ON w.customer = po.name AND w.project = pr.name WHERE pr.id=?", (project_id,)).fetchone()
    finally:
        conn.close()
    return dict(row) if row else None


class ReleaseExists(ValueError):
    pass


def create_cbom_release(project_id: int, label: str, snapshot_id: int | None, created_by: str, cbom_json: str) -> None:
    """Store a named, never-changed CBOM for a project (B-080 phase 2b). The label is unique per project."""
    with _lock:
        conn = get_db()
        try:
            try:
                conn.execute("INSERT INTO cbom_releases (project_id, label, snapshot_id, created_by, created_at, cbom_json) VALUES (?, ?, ?, ?, ?, ?)",
                             (project_id, label, snapshot_id, created_by, datetime.now().isoformat(), cbom_json))
            except sqlite3.IntegrityError:
                raise ReleaseExists(label) from None
            conn.commit()
        finally:
            conn.close()


def list_cbom_releases(project_id: int) -> list[dict]:
    conn = get_db()
    try:
        return [dict(r) for r in conn.execute("SELECT label, snapshot_id, created_by, created_at FROM cbom_releases WHERE project_id=? ORDER BY id", (project_id,))]
    finally:
        conn.close()


def get_cbom_release(project_id: int, label: str) -> str | None:
    conn = get_db()
    try:
        row = conn.execute("SELECT cbom_json FROM cbom_releases WHERE project_id=? AND label=?", (project_id, label)).fetchone()
    finally:
        conn.close()
    return row["cbom_json"] if row else None


def project_learning(customer: str, project: str) -> bool | None:
    """The learning-memory setting of the project a workspace belongs to (portfolio name = customer), or None when
    there is no such project (B-092)."""
    conn = get_db()
    try:
        row = conn.execute("SELECT pr.customer_learning FROM projects pr JOIN portfolios po ON po.id = pr.portfolio_id "
                           "WHERE po.name=? AND pr.name=?", (customer, project)).fetchone()
    finally:
        conn.close()
    return None if row is None else row["customer_learning"] != 0


def update_project(
    project_id: int,
    repo_url=_UNSET,
    business_tier=_UNSET,
    user_type=_UNSET,
    customer_learning=_UNSET,
    crypto_policy=_UNSET,
) -> None:
    """Update mutable project fields. Fields left as _UNSET are not changed.
    Pass None explicitly to clear a nullable field (e.g. repo_url=None)."""
    sets: list[str] = []
    params: list = []
    if repo_url is not _UNSET:
        sets.append("repo_url=?")
        params.append(repo_url)
    if business_tier is not _UNSET:
        sets.append("business_tier=?")
        params.append(business_tier)
    if user_type is not _UNSET:
        sets.append("user_type=?")
        params.append(user_type)
    if customer_learning is not _UNSET:
        sets.append("customer_learning=?")
        params.append(int(bool(customer_learning)))
    if crypto_policy is not _UNSET:
        sets.append("crypto_policy=?")
        params.append(json.dumps(crypto_policy, sort_keys=True) if crypto_policy else None)
    if not sets:
        return
    params.append(project_id)
    with _lock:
        conn = get_db()
        try:
            conn.execute(f"UPDATE projects SET {', '.join(sets)} WHERE id=?", params)
            conn.commit()
        finally:
            conn.close()


def _delete_traces_of_projects(project_ids: list[int]) -> None:
    """B-098 (ADR-045): a project's traces go with the project."""
    from memory import trace_store
    for project_id in project_ids:
        workspace_id = workspace_id_for_project(project_id)
        if workspace_id is not None:
            trace_store.delete_for_workspace(workspace_id)
            outcome_store.delete_for_workspace(workspace_id)                  # B-068: the project's outcomes go with it


def delete_project(project_id: int) -> None:
    """Delete a single project row."""
    _delete_traces_of_projects([project_id])
    with _lock:
        conn = get_db()
        try:
            conn.execute("DELETE FROM projects WHERE id=?", (project_id,))
            conn.commit()
        finally:
            conn.close()


def backfill_telemetry_scan_id(run_id: str, scan_id: int) -> None:
    """Set scan_id on all telemetry spans for a run_id after save_scan() returns."""
    with _lock:
        conn = get_db()
        try:
            conn.execute(
                "UPDATE telemetry SET scan_id=? WHERE run_id=?",
                (scan_id, run_id),
            )
            conn.commit()
        finally:
            conn.close()


def get_telemetry_summary(workspace_id: int, n_scans: int = 20) -> dict:
    """
    Return aggregated telemetry for the last n_scans scans of this workspace.

    Returns:
        last_scan_latency: {agent: duration_ms} for the most recent scan_id
        agent_avg_ms:      {agent: avg_duration_ms} across last n_scans
        error_rate:        fraction of spans that had an error (0.0–1.0)
        quality_trend:     [{timestamp, overall_score}] from eval_history (last 20)
        total_spans:       total telemetry spans recorded for this workspace
    """
    conn = get_db()
    try:
        # Identify the last N distinct runs for this workspace (by run_id)
        run_rows = conn.execute(
            """
            SELECT DISTINCT run_id, MAX(id) AS max_id FROM telemetry
            WHERE workspace_id=? AND run_id IS NOT NULL
            GROUP BY run_id
            ORDER BY max_id DESC LIMIT ?
            """,
            (workspace_id, n_scans),
        ).fetchall()
        run_ids = [r["run_id"] for r in run_rows]

        if not run_ids:
            spans = []
        else:
            placeholders = ",".join("?" * len(run_ids))
            spans = conn.execute(
                f"""
                SELECT agent, duration_ms, prompt_tokens, completion_tokens,
                       error, run_id, cost_usd
                FROM telemetry
                WHERE workspace_id=? AND run_id IN ({placeholders})
                ORDER BY id ASC
                """,
                [workspace_id, *run_ids],
            ).fetchall()

        spans = [dict(s) for s in spans]

        # Last scan latency breakdown — spans from the most recent run_id
        last_run_id = run_ids[0] if run_ids else None
        last_scan_latency = {
            s["agent"]: round(s["duration_ms"], 1)
            for s in spans if s["run_id"] == last_run_id
        }

        # Average latency per agent across all retrieved scans
        from collections import defaultdict
        agent_totals: dict[str, list[float]] = defaultdict(list)
        for s in spans:
            agent_totals[s["agent"]].append(s["duration_ms"])
        agent_avg_ms = {
            agent: round(sum(vals) / len(vals), 1)
            for agent, vals in agent_totals.items()
        }

        # Error rate (across all retrieved runs)
        total = len(spans)
        errors = sum(1 for s in spans if s["error"])
        error_rate = round(errors / total, 3) if total else 0.0

        # Quality trend from eval_history
        eval_rows = conn.execute(
            """
            SELECT timestamp, overall_score, overall_passed
            FROM eval_history WHERE workspace_id=?
            ORDER BY timestamp DESC, id DESC LIMIT 20
            """,
            (workspace_id,),
        ).fetchall()
        quality_trend = [
            {"timestamp": r["timestamp"], "score": round(r["overall_score"] or 0, 3), "passed": bool(r["overall_passed"])}
            for r in reversed(eval_rows)
        ]

        # Cost summary — per-run totals for trend + last scan breakdown
        cost_summary: dict = {
            "last_scan_usd": 0.0,
            "per_agent_usd": {},
            "cost_trend": [],
            "projected_monthly_usd": 0.0,
        }
        if run_ids:
            run_cost_rows = conn.execute(
                f"""
                SELECT run_id, SUM(cost_usd) AS total_usd, MAX(ts) AS run_ts
                FROM telemetry
                WHERE workspace_id=? AND run_id IN ({placeholders})
                GROUP BY run_id
                ORDER BY run_ts ASC
                """,
                [workspace_id, *run_ids],
            ).fetchall()
            run_cost_rows = [dict(r) for r in run_cost_rows]

            per_agent: dict[str, float] = {}
            for s in spans:
                if s["run_id"] == last_run_id:
                    agent = s["agent"]
                    per_agent[agent] = round(per_agent.get(agent, 0.0) + (s["cost_usd"] or 0.0), 6)

            last_scan_usd = next(
                (r["total_usd"] or 0.0 for r in run_cost_rows if r["run_id"] == last_run_id), 0.0
            )

            cost_trend = [
                {"timestamp": r["run_ts"], "total_usd": round(r["total_usd"] or 0.0, 6)}
                for r in run_cost_rows
            ]

            projected = 0.0
            if len(run_cost_rows) >= 2:
                from datetime import datetime as _dt
                t_first = _dt.fromisoformat(run_cost_rows[0]["run_ts"])
                t_last  = _dt.fromisoformat(run_cost_rows[-1]["run_ts"])
                span_days = max((t_last - t_first).total_seconds() / 86400, 1 / 24)
                avg_cost = sum(r["total_usd"] or 0.0 for r in run_cost_rows) / len(run_cost_rows)
                projected = round(avg_cost * (len(run_cost_rows) / span_days) * 30, 2)

            cost_summary = {
                "last_scan_usd":        round(last_scan_usd, 6),
                "per_agent_usd":        per_agent,
                "cost_trend":           cost_trend,
                "projected_monthly_usd": projected,
            }

        # Chat spend (B-025) is recorded as agent "chat" spans outside any scan run
        chat_row = conn.execute(
            "SELECT COALESCE(SUM(cost_usd), 0) AS usd, COUNT(*) AS n FROM telemetry "
            "WHERE workspace_id=? AND agent='chat'", (workspace_id,)
        ).fetchone()
        cost_summary["chat_usd"] = round(chat_row["usd"], 6)
        cost_summary["chat_turns"] = chat_row["n"]

        return {
            "last_scan_latency": last_scan_latency,
            "agent_avg_ms": agent_avg_ms,
            "error_rate": error_rate,
            "quality_trend": quality_trend,
            "total_spans": total,
            "cost_summary": cost_summary,
        }
    finally:
        conn.close()


# ── One transaction across several of the functions above (B-060, ADR-042) ─────────────────────────────────────────

class _TxnConn:
    """The connection of an open transaction: each function's commit() and close() leave it to transaction()."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def __getattr__(self, name: str):
        return getattr(self._conn, name)

    def commit(self) -> None:
        pass

    def close(self) -> None:
        pass


@contextlib.contextmanager
def transaction():
    """Everything written through this module's functions inside the block is committed together, or not at all."""
    if getattr(_txn, "conn", None) is not None:
        raise RuntimeError("transactions do not nest")
    conn = get_db()
    conn.execute("BEGIN IMMEDIATE")
    _txn.conn = _TxnConn(conn)
    try:
        yield
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        _txn.conn = None
        conn.close()
