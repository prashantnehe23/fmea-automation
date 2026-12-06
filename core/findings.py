"""
core/findings.py — B-031 (ADR-019): finding identity and lifecycle states.

Identity: a hash of the code the finding points at (its evidence quote, with file paths, line numbers
and quoting stripped), not of its name. A pure rename of the scenario text or a move of the file keeps
the same identity; embedding similarity (memory/scenario_registry.py) remains the fallback when the
quote itself changes. The threat class joins the hash when the discovery engine (B-028) supplies one.

Lifecycle:
  new            first reported
  confirmed      seen again by a later scan
  fix_candidate  a later scan did not reproduce it: shown for confirmation, never silently dropped or kept
  fixed          a person confirmed the fix
  regressed      reported again after it was fixed
  accepted       a person accepted the risk
  unresolved     could not be decided (set by the discovery engine, B-028)
"""

from __future__ import annotations

import hashlib
import re

STATES = ("new", "confirmed", "fix_candidate", "fixed", "regressed", "accepted", "unresolved", "dismissed")
# Findings the saboteur is asked to reproduce on every scan while their weakness is still in the code
EXPECTED_STATES = frozenset({"new", "confirmed", "regressed", "accepted", "unresolved"})
# States a scan may move to fix_candidate when it no longer reproduces the finding
FIXABLE_BY_SCAN = frozenset({"new", "confirmed", "regressed"})
# States a person may set by hand
MANUAL_TARGETS = frozenset({"fixed", "confirmed", "accepted", "dismissed"})      # dismissed: "Not a real finding" (B-068, ADR-019 amendment)

MIN_QUOTE_CHARS = 20
_PATH_REF = re.compile(r"[\w./\\-]+\.\w{1,8}:\d+(?:\s*-\s*\d+)?")
_LINE_PREFIX = re.compile(r"(?m)^\s*\d+\s*[|:]\s?")


def finding_identity(evidence: str | None) -> str | None:
    """Stable key from the code quote in a finding's evidence, or None when there is no usable quote."""
    if not evidence:
        return None
    text = _PATH_REF.sub(" ", evidence)
    text = _LINE_PREFIX.sub("", text)
    text = re.sub(r"[`'\"]", "", text).lower()
    text = re.sub(r"\s+", " ", text).strip(" .,;:-")
    if len(text) < MIN_QUOTE_CHARS:      # `return x` is not evidence of one particular weakness
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


# ── B-061 (ADR-041): the stable finding id ─────────────────────────────────────

_ID = re.compile(r"f_[0-9a-f]{16}")
_CHILD_LISTS = ("controls", "risks", "root_causes", "remediations", "validations")


def _seed(identity_key: str | None, name: str) -> str:
    return identity_key or re.sub(r"\s+", " ", (name or "").strip().lower())


def finding_id_for(workspace_id: int, seed: str, taken: set[str] | frozenset[str] = frozenset()) -> str:
    """The id minted for a finding the first time it is registered: `f_` and 16 hex characters of a hash of the
    project and the seed (the finding's identity key, else its normalised name). A taken id gets a numeric suffix in the
    seed, so two findings with one name get two ids. Stored once, never recomputed (ADR-041)."""
    n = 1
    while True:
        text = f"{workspace_id}:{seed}" + (f"#{n}" if n > 1 else "")
        fid = "f_" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        if fid not in taken:
            return fid
        n += 1


def failure_from_stored(stored: dict):
    """A stored finding as a FailureMode, with its stable id (B-061). `FailureMode(**stored)` drops `finding_id` on purpose (its input
    coercion is for model output, and a model must not choose ids), so every place that reads findings back from storage uses this."""
    from core.models import FailureMode
    failure = FailureMode(**stored)
    fid = stored.get("finding_id")
    return failure.model_copy(update={"finding_id": fid}) if isinstance(fid, str) and _ID.fullmatch(fid) else failure


def finding_uri_token(finding_id: str) -> str:
    """The URL-safe token an `fmea:` finding URI is built from (B-087, ADR-040). The id itself, checked."""
    if not isinstance(finding_id, str) or not _ID.fullmatch(finding_id):
        raise ValueError(f"not a finding id: {finding_id!r}")
    return finding_id


def match_finding_ids(workspace_id: int, items: list[tuple[str, str | None, str]], rows: list[dict]) -> list[str]:
    """One id per finding, given as (name, identity_key, id already carried). A carried id is kept. Otherwise a registry
    row is claimed one-to-one: among the rows not yet claimed that have the finding's name, the one with its identity
    key (else the first); failing that the one row with its identity key (a renamed finding); a finding that matches no
    row gets a new id. This is the order the scan pipeline already uses (name first, then identity)."""
    taken = {r["finding_id"] for r in rows if r.get("finding_id")} | {i for _, _, i in items if i}
    claimed: set[str] = {i for _, _, i in items if i}
    out = []
    for name, identity, carried in items:
        if carried:
            out.append(carried)
            continue
        free = [r for r in rows if r.get("finding_id") and r["finding_id"] not in claimed]
        same_name = [r for r in free if r.get("failure_mode") == name]
        by_identity = [r for r in rows if identity and r.get("identity_key") == identity]
        row = next((r for r in same_name if identity and r.get("identity_key") == identity), None) or (same_name[0] if same_name else None)
        if row is None and len(by_identity) == 1 and by_identity[0].get("finding_id") not in claimed:
            row = by_identity[0]
        if row is None:
            fid = finding_id_for(workspace_id, _seed(identity, name), taken)
            taken.add(fid)
        else:
            fid = row["finding_id"]
        claimed.add(fid)
        out.append(fid)
    return out


def _get(item, key):
    return item.get(key) if isinstance(item, dict) else getattr(item, key, None)


def _set(item, key, value) -> None:
    if isinstance(item, dict):
        item[key] = value
    else:
        setattr(item, key, value)


def ensure_finding_ids(workspace_id: int, result: dict, rows: list[dict]) -> dict:
    """A scan, as plain dicts (stored or cached) or as the pipeline's models, with `finding_id` on every finding and every
    per-finding record. Scans stored before B-061 have none: ids come from the registry row the finding matches, else are
    minted the way the registry backfill mints them, so the same scan always gets the same ids. Children pair with a
    finding by position when the lists are as long as the findings, else by name, never twice to one finding."""
    failures = list(result.get("failures") or [])
    ids = match_finding_ids(workspace_id, [(_get(f, "failure_mode") or "", finding_identity(_get(f, "evidence")), _get(f, "finding_id") or "")
                                           for f in failures], rows)
    by_name: dict[str, list[str]] = {}
    for f, fid in zip(failures, ids):
        _set(f, "finding_id", fid)
        by_name.setdefault(_get(f, "failure_mode") or "", []).append(fid)
    linkage = result.get("scenario_linkage")
    lists = [result.get(k) or [] for k in _CHILD_LISTS] + [(_get(linkage, "explanations") if linkage is not None else None) or []]
    for items in lists:
        queues = {k: list(v) for k, v in by_name.items()}
        for k, item in enumerate(items):
            if _get(item, "finding_id"):
                continue
            if len(items) == len(failures):
                _set(item, "finding_id", ids[k])
            elif queues.get(_get(item, "failure_mode") or ""):
                _set(item, "finding_id", queues[_get(item, "failure_mode")].pop(0))
    return result
