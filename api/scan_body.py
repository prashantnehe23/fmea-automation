"""
api/scan_body.py — B-071 (ADR-043): the body of a scan job, built from the request's plain values, so the same body can be built
again when a failed or cancelled job is resumed. The spec is what is stored on the job beside its source.
"""

from __future__ import annotations

from dataclasses import asdict

from api.store import finish_scan_result
from core import budget
from core.workspace import WorkspaceContext
from workflows.fmea_pipeline import run_fmea


def spec_for(req, ws: WorkspaceContext | None, **extra) -> dict:
    return {"max_spend_usd": req.max_spend_usd, "max_failure_modes": req.max_failure_modes, "force_rerun": req.force_rerun,
            "discovery": req.discovery, "workspace": asdict(ws) if ws else None, **extra}


def make(kind: str, code: str, spec: dict, run=None):
    """body(job_id, on_progress) -> (result, extra complete-event fields) for a 'scan' or a 'github_scan'."""
    ws = WorkspaceContext(**spec["workspace"]) if spec.get("workspace") else None
    github = kind == "github_scan"

    def body(job_id, on_progress):
        result = budget.run_scan(spec["max_spend_usd"], ws, run or run_fmea,
                                 code,
                                 max_failure_modes=spec["max_failure_modes"],
                                 force_rerun=spec["force_rerun"],
                                 workspace=ws,
                                 on_progress=on_progress,
                                 discovery=spec["discovery"],
                                 **({"scope": spec["scope"], "batches": spec["batches"]} if github else {}))
        if github:
            return finish_scan_result(result, code, known_paths=spec["known_paths"]), {"repo": spec["repo"]}
        return finish_scan_result(result, code), None

    return body
