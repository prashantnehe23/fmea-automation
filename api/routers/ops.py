"""
api/routers/ops.py — B-067 and B-098 phase 3 (ADR-045).

GET /api/ops/summary         — recent failures, provider status, queue depth, the last retention run (administrators)
GET /api/ops/bundle          — the diagnostic bundle as a download: no keys, tokens, source or finding text (administrators)
GET /api/agents/performance  — per agent, model and prompt version over time, with a flag for a drop (administrators and security engineers)
"""

import json

from fastapi import APIRouter, Query
from fastapi.responses import Response

from core import agent_performance, ops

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
