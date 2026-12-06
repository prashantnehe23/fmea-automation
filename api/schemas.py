"""
api/schemas.py — Pydantic request/response models and result serialisation.
"""

from __future__ import annotations

import dataclasses
from typing import Any

from pydantic import BaseModel, Field


# ── Request models ────────────────────────────────────────────────────────────

class WorkspaceIn(BaseModel):
    customer: str
    project: str
    function: str = ""
    business_tier: str = "Tier 1"
    user_type: str = "external_customers"
    business_context: str = ""
    customer_learning: bool = True


class PortfolioIn(BaseModel):
    name: str


class ProjectIn(BaseModel):
    name: str
    repo_url: str | None = None
    business_tier: str = "Tier 1"
    user_type: str = "external_customers"


class ProjectPatch(BaseModel):
    repo_url: str | None = None
    business_tier: str | None = None
    user_type: str | None = None
    customer_learning: bool | None = None
    crypto_policy: dict | None = None


class ModelPatch(BaseModel):
    model: str


class ReasoningPatch(BaseModel):
    level: str


class SpendPatch(BaseModel):
    """B-063: the spend ceilings, in USD; fields left out stay as they are."""
    scan_usd: float | None = Field(None, gt=0, le=10000)
    request_usd: float | None = Field(None, gt=0, le=10000)
    day_usd: float | None = Field(None, gt=0, le=10000)


class ApiKeyBody(BaseModel):
    api_key: str


class EndpointBody(BaseModel):
    endpoint: str


class CustomModelBody(BaseModel):
    provider: str
    id: str
    display: str = ""
    prompt_per_1m: float | None = None
    completion_per_1m: float | None = None


class RepoCredentialBody(BaseModel):
    owner: str = ""          # GitHub user or organisation; empty or "*" = any owner
    token: str
    repos: list[str] | None = None     # B-064: limit the token to these repositories (owner/repo or owner/*); none = everything it reaches


class ScanRequest(BaseModel):
    code: str
    workspace: WorkspaceIn | None = None
    max_failure_modes: int | None = None     # None = no cap on what is reported (B-028 phase 0)
    force_rerun: bool = False
    discovery: str = Field("scenarios", pattern="^(scenarios|paths)$")   # 'paths': exploit paths across components (B-028 phase B)
    max_spend_usd: float | None = Field(None, gt=0)   # B-063: lowers this scan's ceiling; never raises it
    confirmed_estimate_usd: float | None = Field(None, ge=0)   # B-097: the estimate the person saw and accepted


class RemediateRequest(BaseModel):
    scan_id: int


# ── Serialisation ─────────────────────────────────────────────────────────────

def _to_jsonable(obj: Any) -> Any:
    """Recursively convert Pydantic models and dataclasses to JSON-safe types."""
    if isinstance(obj, BaseModel):
        return obj.model_dump()
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.asdict(obj)
    if isinstance(obj, list):
        return [_to_jsonable(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _to_jsonable(v) for k, v in obj.items()}
    # numpy arrays are not JSON-safe; skip (embeddings never go to the frontend)
    try:
        import numpy as np  # type: ignore
        if isinstance(obj, np.ndarray):
            return None
    except ImportError:
        pass
    return obj


def serialize_result(result: dict) -> dict:
    """
    Convert a run_fmea() result dict to a fully JSON-serialisable dict.

    Handles Pydantic models (model_dump), dataclasses (asdict), numpy arrays
    (dropped), and plain Python primitives.
    """
    out: dict[str, Any] = {}
    for k, v in result.items():
        if k == "workspace" and v is not None and dataclasses.is_dataclass(v):
            out[k] = dataclasses.asdict(v)
        else:
            out[k] = _to_jsonable(v)
    return out
