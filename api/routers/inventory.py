"""
Customer asset inventory routes (B-088, ADR-040).

POST /api/portfolios/{id}/inventory — import a CSV or CMDB-style JSON inventory for a customer (portfolio). Rows with an
                                       unmapped class or without an id and name are rejected and logged, never created.
GET  /api/portfolios/{id}/inventory — the stored entities and the rejection log
"""
import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import memory.db as db
from core import inventory_import
from core.catalog import Catalog

router = APIRouter()


class InventoryBody(BaseModel):
    format: str
    content: str


@router.post("/api/portfolios/{portfolio_id}/inventory", status_code=201)
def import_inventory(portfolio_id: int, body: InventoryBody):
    if not db.portfolio_exists(portfolio_id):
        raise HTTPException(404, "Unknown portfolio")
    try:
        parsed = inventory_import.parse(body.content, body.format.strip().lower())
    except inventory_import.InventoryError as exc:
        raise HTTPException(422, str(exc)) from None
    catalog = Catalog()
    uris = catalog.add_inventory(parsed["accepted"], scope=f"portfolio-{portfolio_id}")
    entries = [{**item, "uri": uri} for item, uri in zip(parsed["accepted"], uris)]
    batch = f"{datetime.now():%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}"
    db.save_inventory(portfolio_id, batch, entries, parsed["rejected"])
    return {"batch": batch, "accepted": len(entries), "rejected": parsed["rejected"]}


@router.get("/api/portfolios/{portfolio_id}/inventory")
def get_inventory(portfolio_id: int):
    if not db.portfolio_exists(portfolio_id):
        raise HTTPException(404, "Unknown portfolio")
    return db.get_inventory(portfolio_id)
