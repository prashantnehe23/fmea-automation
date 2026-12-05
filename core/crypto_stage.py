"""core/crypto_stage.py — B-080 phase 2: the `crypto` pipeline stage (model context pass and vulnerability enrichment).

Kept apart from core/crypto_scan.py, which must stay free of model and network code (phase 1 is deterministic).
The stage returns only `context` and `enrichment`; the inventory itself is built at the end of the scan.
"""
from __future__ import annotations

import logging

from core import crypto_context, crypto_scan, osv

_log = logging.getLogger(__name__)


def run(code: str, scope: dict | None) -> dict:
    """Never raises for an ordinary failure (a scan must not die of its crypto context); a spend stop, a provider block
    and a replay miss are not ordinary failures and still stop the stage."""
    try:
        files = crypto_scan.files_from_code(code, scope)
        inventory = crypto_scan.scan(files, (scope or {}).get("secrets"))
        return {"context": crypto_context.run(files, inventory), "enrichment": osv.enrich(inventory["assets"])}
    except Exception:
        _log.warning("crypto stage failed", exc_info=True)
        return {"context": {"status": "failed"}, "enrichment": {"status": "failed"}}
