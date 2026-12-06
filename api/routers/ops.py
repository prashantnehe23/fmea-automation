"""
api/routers/ops.py — B-067 and B-098 phase 3 (ADR-045).

GET /api/ops/summary         — recent failures, provider status, queue depth, the last retention run (administrators)
GET /api/ops/bundle          — the diagnostic bundle as a download: no keys, tokens, source or finding text (administrators)
GET /api/projects/{id}/outcomes — triage acceptance, score agreement and fix acceptance of a project (members, B-068)
GET /api/outcomes/by-agent    — the same per agent, model and prompt version across the organisation (administrators and security engineers)
GET /api/agents/performance  — per agent, model and prompt version over time, with a flag for a drop (administrators and security engineers)
"""

import json

from fastapi import APIRouter, Query
from fastapi.responses import Response

import memory.db as db
from core import agent_performance, ops, outcomes
from memory import outcome_store

router = APIRouter(tags=["operations"])


@router.get("/api/ops/summary")
def ops_summary():
    return ops.summary()


@router.get("/api/ops/bundle")
def ops_bundle():
    return Response(json.dumps(ops.bundle(), indent=2, default=str), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="fmea-diagnostics.json"'})


@router.get("/api/agents/performance")
def agents_performance(agent: str | None = Query(None, max_length=40), model: str | None = Query(None, max_length=80),
                       days: int = Query(90, ge=1, le=730)):
    return agent_performance.performance(agent, model, days)


@router.get("/api/projects/{project_id}/outcomes")
def project_outcomes(project_id: int, days: int = Query(90, ge=1, le=730)):
    """What people decided about this project's findings and fixes. Counts and rates; never a person's name."""
    workspace_id = db.workspace_id_for_project(project_id)
    events = outcome_store.events(workspace_id, days) if workspace_id else []
    return {"days": days, "min_decided": outcomes.MIN_DECIDED, **outcomes.metrics([e for e in events if e["source"] == "human"])}


@router.get("/api/outcomes/by-agent")
def outcomes_by_agent(days: int = Query(90, ge=1, le=730)):
    return {"days": days, "min_decided": outcomes.MIN_DECIDED, "agents": outcomes.by_agent(outcome_store.events(None, days))}
