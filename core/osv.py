"""core/osv.py — B-080 phase 2 (ADR-038, ADR-040 decision 8): known vulnerabilities in the crypto libraries a project names.

A best-effort enricher. It sends only a library name and an exact version to OSV (api.osv.dev, which aggregates GHSA and the
Go vulnerability database): no code, no repository name. One attempt, a short timeout, and any failure becomes
`{"status": "unavailable"}`: a slow or unreachable feed never blocks or fails a scan.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.request

_log = logging.getLogger(__name__)

# The engineer decides the default (B-080 phase 2, D1): whether a scan queries OSV when FMEA_OSV_LOOKUP is not set.
OSV_LOOKUP_DEFAULT = True
URL = "https://api.osv.dev/v1/querybatch"
TIMEOUT_SECONDS = 5
MAX_QUERIES = 200
_ECOSYSTEM = {"pypi": "PyPI", "npm": "npm", "maven": "Maven", "nuget": "NuGet", "go": "Go"}


def enabled() -> bool:
    value = os.environ.get("FMEA_OSV_LOOKUP", "").strip().lower()
    return OSV_LOOKUP_DEFAULT if value == "" else value not in ("0", "false", "off", "no")


def enrich(assets: list[dict]) -> dict:
    """Advisories for the dependency assets that carry an exact version. Never raises."""
    deps = [a for a in assets if a.get("source") == "dependency"]
    pinned = [a for a in deps if a.get("version") and a.get("ecosystem") in _ECOSYSTEM][:MAX_QUERIES]
    out = {"status": "ok", "source": "osv", "queried": len(pinned), "advisories": [],
           "unpinned": sorted(a["library"] for a in deps if not a.get("version"))}
    if not enabled():
        return {**out, "status": "disabled", "queried": 0}
    if not pinned:
        return out
    body = json.dumps({"queries": [{"package": {"name": a["library"], "ecosystem": _ECOSYSTEM[a["ecosystem"]]}, "version": a["version"]}
                                   for a in pinned]}).encode()
    try:
        request = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            results = json.loads(response.read().decode("utf-8"))["results"]
        for asset, result in zip(pinned, results):
            ids = sorted({str(v["id"]) for v in (result or {}).get("vulns", []) if isinstance(v, dict) and v.get("id")})
            if ids:
                out["advisories"].append({"asset": asset["id"], "library": asset["library"], "version": asset["version"], "ids": ids})
    except Exception as exc:                                  # a feed that is slow, closed or odd must not stop the scan
        _log.warning("OSV lookup unavailable: %s", type(exc).__name__)
        return {**out, "status": "unavailable", "reason": type(exc).__name__, "advisories": []}
    return out
