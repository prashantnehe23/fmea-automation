"""core/inventory_import.py — B-088 (ADR-040 decisions 5 and 6): the customer's asset inventory as a best-effort enricher.

Two generic formats, read with the standard library: a CSV (`id,name,class,environment,repo,path`) and a CMDB-style JSON
(`{"result": [{"id", "name", "class", "repo", "path"}]}`). A row becomes an estate entity only if its class is in the
vocabulary's class table and it has an id and a name. Every other row is rejected and logged with its reason: an
unvalidated string never becomes an entity. Nothing here guesses.
"""
from __future__ import annotations

import csv
import io
import json

from core import ontology
from core.untrusted import sanitize_text

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10_000
FIELD_LIMIT = 200


class InventoryError(ValueError):
    """The file as a whole cannot be read (too big, not the named format)."""


def _rows(text: str, fmt: str) -> list[dict]:
    if len(text.encode("utf-8", "replace")) > MAX_BYTES:
        raise InventoryError(f"The inventory is larger than {MAX_BYTES // (1024 * 1024)} MB.")
    try:
        if fmt == "csv":
            rows = list(csv.DictReader(io.StringIO(text)))
        elif fmt == "json":
            data = json.loads(text)
            rows = data.get("result") if isinstance(data, dict) else data
            if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                raise InventoryError('A JSON inventory is {"result": [ {...}, ... ]}.')
        else:
            raise InventoryError("The format is csv or json.")
    except (csv.Error, ValueError) as exc:
        if isinstance(exc, InventoryError):
            raise
        raise InventoryError(f"The {fmt} file could not be read: {type(exc).__name__}.") from None
    if len(rows) > MAX_ROWS:
        raise InventoryError(f"The inventory has more than {MAX_ROWS} rows.")
    return rows


def parse(text: str, fmt: str, vocab: dict | None = None) -> dict:
    """{"accepted": [entry...], "rejected": [{"row", "reason"}]}. An entry is
    {external_id, label, type, repo, path}; the caller mints its URI through the catalog."""
    classes = (vocab or ontology.load_vocab())["catalog"]["classes"]
    accepted, rejected, seen = [], [], set()
    for number, row in enumerate(_rows(text, fmt), 1):
        clean = {k: str(v).strip() for k, v in row.items() if isinstance(k, str) and v is not None and not isinstance(v, (dict, list))}
        reason = None
        if not clean.get("id"):
            reason = "missing id"
        elif not clean.get("name"):
            reason = "missing name"
        elif clean.get("class", "").lower() not in classes:
            reason = f"unmapped class {sanitize_text(clean.get('class', ''), 40)!r}"
        elif any(len(v) > FIELD_LIMIT for v in clean.values()):
            reason = f"a field is longer than {FIELD_LIMIT} characters"
        elif clean["id"] in seen:
            reason = "duplicate id in this file"
        if reason:
            rejected.append({"row": number, "id": sanitize_text(clean.get("id", ""), 40), "reason": reason})
            continue
        seen.add(clean["id"])
        accepted.append({"external_id": clean["id"], "label": sanitize_text(clean["name"], FIELD_LIMIT),
                         "type": classes[clean["class"].lower()], "repo": clean.get("repo", ""), "path": clean.get("path", "")})
    return {"accepted": accepted, "rejected": rejected}
