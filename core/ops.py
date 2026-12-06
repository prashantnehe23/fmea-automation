"""
core/ops.py — B-067: what an administrator sees about the running install, and the diagnostic bundle.

Everything here is built from a list of what to include, never by copying a table or the settings file: the bundle holds job
and span metadata, provider status without keys, queue depth and non-secret settings, and no key, token, password, scanned code,
business context or finding text.
"""

from __future__ import annotations

from datetime import datetime, timezone

import memory.db as db
from memory import migrations
from core import budget, providers, scan_jobs
from core.settings import get_setting
from core.version import APP_VERSION
from memory import scan_jobs as jobs
from memory import trace_store

SAFE_SETTINGS = ("active_model", "reasoning_level", "spend_ceiling_scan_usd", "spend_ceiling_request_usd", "spend_ceiling_day_usd",
                 "source_retention_days", "trace_retention_days", "trace_baseline_factor", "agent_regression_drop")


def recent_failures(limit: int = 20) -> list[dict]:
    rows = trace_store._read(
        "SELECT j.id, j.kind, j.state, j.error_stage, j.error_message, j.finished_at, j.run_id, j.attempt, w.customer, w.project FROM scan_jobs j"
        " LEFT JOIN workspaces w ON w.id = j.workspace_id WHERE j.state='failed' ORDER BY j.id DESC LIMIT ?", (limit,))
    return [{"job_id": r["id"], "kind": r["kind"], "project": f"{r['customer']} / {r['project']}" if r["customer"] else None, "stage": r["error_stage"],
             "message": r["error_message"], "finished_at": r["finished_at"], "run_id": r["run_id"], "attempt": r["attempt"]} for r in rows]


def provider_status() -> list[dict]:
    """Whether each provider is ready and whether its key was last seen valid; never the key or any part of it."""
    return [{"id": pid, "display": cfg["display"], "configured": providers.is_configured(pid), "status": providers.key_status(pid)}
            for pid, cfg in providers.PROVIDERS.items()]


def queue() -> dict:
    running = trace_store._read("SELECT COUNT(*) AS n FROM scan_jobs WHERE state='running'")[0]["n"]
    queued = trace_store._read("SELECT COUNT(*) AS n FROM scan_jobs WHERE state='queued'")[0]["n"]
    return {"running": running, "queued": queued, "workers": scan_jobs.workers(), "queue_limit": scan_jobs.queue_limit()}


def summary() -> dict:
    return {"version": APP_VERSION, "failures": recent_failures(), "providers": provider_status(), "queue": queue(),
            "retention": get_setting("last_retention_run"), "key_owner": budget.key_owner()}


def bundle() -> dict:
    spans = trace_store._read("SELECT stage, model, status, COUNT(*) AS spans, AVG(duration_ms) AS avg_ms, SUM(cost_usd) AS cost_usd, SUM(repairs) AS repairs,"
                              " SUM(truncated) AS truncated FROM trace_spans GROUP BY stage, model, status ORDER BY stage")
    warnings = trace_store._read("SELECT stage, reason, COUNT(*) AS n FROM trace_events WHERE kind='warning' GROUP BY stage, reason ORDER BY n DESC LIMIT 50")
    return {"generated_at": datetime.now(timezone.utc).isoformat(), **summary(),
            "schema_version": migrations.user_version(db._DB_PATH),
            "settings": {k: get_setting(k) for k in SAFE_SETTINGS}, "stage_totals": spans, "warnings": warnings}
