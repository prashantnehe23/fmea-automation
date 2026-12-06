"""
api/store.py — In-memory result stores shared across routers.

Both /api/scan and /api/github/scan produce scan results that
/api/remediate needs to consume.  A single neutral module prevents
circular imports between those routers.
"""

from __future__ import annotations

import itertools
from typing import Any

from api.schemas import WorkspaceIn
from core.workspace import WorkspaceContext, with_project_learning

# ── ID generator (reset on server restart — fine for a local tool) ───────────
# Scans no longer have a store or counter here: a scan's id is its job id (core/scan_jobs.py, B-060).

_rem_id_gen  = itertools.count(1)

def next_rem_id() -> int:
    return next(_rem_id_gen)

# ── Stores ────────────────────────────────────────────────────────────────────

# remediation_id → list[dict]
remediation_store: dict[int, list[dict[str, Any]]] = {}

# remediation_id → {"workspace_id": int | None, "user_id": int | None}: who may read the result (B-064)
remediation_owner: dict[int, dict[str, int | None]] = {}

# ── Shared helpers ────────────────────────────────────────────────────────────

def finish_scan_result(result: dict, code: str, known_paths: list[str] | None = None) -> dict:
    """Serialise a finished scan and keep what the results chat needs. A scan the budget stopped is a partial result: it is
    the job's result, but it never becomes the project's stored snapshot (B-063)."""
    from api.schemas import serialize_result
    from core.chat import persist_scan_for_chat
    serialized = serialize_result(result)
    if not serialized.get("budget_reached"):
        persist_scan_for_chat(serialized, code, known_paths=known_paths)      # B-025: results chat memory
    return serialized


def build_workspace(ws_in: WorkspaceIn) -> WorkspaceContext:
    """Convert a WorkspaceIn request model to a WorkspaceContext dataclass."""
    return with_project_learning(WorkspaceContext(
        customer=ws_in.customer,
        project=ws_in.project,
        function=ws_in.function,
        business_tier=ws_in.business_tier,
        user_type=ws_in.user_type,
        business_context=ws_in.business_context,
        customer_learning=ws_in.customer_learning,
    ))
