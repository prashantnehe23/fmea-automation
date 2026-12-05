"""
Crypto inventory routes (B-080 phase 2b, ADR-038).

GET  /api/projects/{id}/crypto/stubs        — post-quantum migration test stubs from the project's latest stored inventory
POST /api/projects/{id}/cbom-releases       — freeze the latest stored inventory as a named CBOM (never changed afterwards)
GET  /api/projects/{id}/cbom-releases       — the project's releases
GET  /api/projects/{id}/cbom-releases/{label} — one release: the CycloneDX 1.6 document as it was frozen
"""
import json
import re

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

import memory.db as db
from core import cbom

router = APIRouter()
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


class ReleaseBody(BaseModel):
    label: str


def _latest_inventory(project_id: int) -> tuple[dict, int | None, str]:
    if not db.project_exists(project_id):
        raise HTTPException(404, "Unknown project")
    workspace = db.project_workspace(project_id)
    snapshot = db.get_latest_snapshot(workspace["workspace_id"]) if workspace else None
    inventory = ((snapshot or {}).get("findings") or {}).get("crypto_inventory")
    if not inventory or "assets" not in inventory:
        raise HTTPException(409, "No stored scan of this project has a crypto inventory yet. Scan the project first.")
    return inventory, snapshot["id"], workspace["project"]


@router.get("/api/projects/{project_id}/crypto/stubs")
def stubs(project_id: int):
    inventory, _, _ = _latest_inventory(project_id)
    return {"stubs": inventory.get("stubs", [])}


@router.get("/api/projects/{project_id}/crypto/exposure")
def exposure(project_id: int):
    inventory, _, _ = _latest_inventory(project_id)
    return {"quantum_exposure": inventory.get("quantum_exposure", [])}


@router.post("/api/projects/{project_id}/cbom-releases", status_code=201)
def create_release(project_id: int, body: ReleaseBody, request: Request):
    label = body.label.strip()
    if not _LABEL.fullmatch(label):
        raise HTTPException(422, "A release label is 1 to 64 letters, digits, dots, dashes or underscores, starting with a letter or digit.")
    inventory, snapshot_id, project = _latest_inventory(project_id)
    document = cbom.dumps(cbom.to_cbom(inventory, project=project, version=label))
    try:
        db.create_cbom_release(project_id, label, snapshot_id, request.state.user.get("username") or "", document)
    except db.ReleaseExists:
        raise HTTPException(409, f"A release called {label} already exists for this project. Releases are never changed; use a new label.") from None
    return {"label": label, "snapshot_id": snapshot_id}


@router.get("/api/projects/{project_id}/cbom-releases")
def list_releases(project_id: int):
    if not db.project_exists(project_id):
        raise HTTPException(404, "Unknown project")
    return db.list_cbom_releases(project_id)


@router.get("/api/projects/{project_id}/cbom-releases/{label}")
def get_release(project_id: int, label: str):
    document = db.get_cbom_release(project_id, label)
    if document is None:
        raise HTTPException(404, "No such release")
    return json.loads(document)
