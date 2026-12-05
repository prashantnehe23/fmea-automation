"""
memory/scenario_registry.py — Scenario locking with semantic deduplication.

After the first successful pipeline run for a workspace, failure modes and their
RPN scores are locked in the DB (via memory/db.py).  On subsequent runs:

1. The saboteur is given the locked names and told to reproduce them verbatim.
2. The actuary short-circuits locked scenarios (no LLM call; uses stored scores).
3. Any scenario the LLM renamed despite the constraint is matched by embedding
   cosine similarity (threshold 0.85) and renamed back to its canonical name.

Embeddings use the active LLM provider's embedding model (see core/providers.py),
so one API key covers chat and embeddings. Each stored embedding is tagged with the
model that produced it; rows from a different model are never compared (incompatible
vector spaces) and are re-embedded the next time the registry is updated.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

import memory.db as db
from core.findings import EXPECTED_STATES, FIXABLE_BY_SCAN, finding_identity

if TYPE_CHECKING:
    from core.models import FailureMode, RiskScore

_SIMILARITY_THRESHOLD = 0.85


# ── Embedding helpers ──────────────────────────────────────────────────────────

def _active_provider() -> str:
    from core.llm import get_model_name
    from core.providers import provider_for_model
    return provider_for_model(get_model_name())


def current_embed_model() -> str | None:
    """Embedding model of the active LLM provider; None when it has none (matching then uses names and identity)."""
    from core.providers import get_provider
    return get_provider(_active_provider()).get("embed_model")


def embed_text(text: str) -> np.ndarray:
    """Return a float32 unit-normalised embedding for text."""
    from core.llm import _get_client            # also refuses to start a call once a spend limit is reached
    if current_embed_model() is None:
        raise RuntimeError("The active provider has no embedding model.")
    resp = _get_client(_active_provider()).embeddings.create(
        model=current_embed_model(), input=text[:2000]
    )
    vec = np.array(resp.data[0].embedding, dtype=np.float32)
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity of two float32 arrays (assumed pre-normalised)."""
    return float(np.dot(a, b))


def _scenario_text(name: str, attack_chain: list[str]) -> str:
    """Canonical text representation used for embedding."""
    first_step = attack_chain[0] if attack_chain else ""
    return f"{name}: {first_step}"


# ── Public API ─────────────────────────────────────────────────────────────────

def get_locked_scenarios(workspace_id: int) -> list[dict]:
    """
    Return all locked scenario dicts for this workspace with any human
    score adjustments overlaid on top of the original actuary values.
    Each dict: failure_mode, severity, occurrence, detection, rpn, embedding (np.ndarray | None).
    """
    scenarios = db.get_locked_scenarios(workspace_id)
    adjustments = db.get_adjustments(workspace_id)
    if not adjustments:
        return scenarios

    # Most-recent adjustment per finding wins (list is already DESC by created_at)
    latest: dict[str, dict] = {}
    for adj in adjustments:
        latest.setdefault(adj["finding_id"], adj)

    for scenario in scenarios:
        adj = latest.get(scenario["finding_id"])
        if adj:
            scenario["severity"]   = adj["new_s"]
            scenario["occurrence"] = adj["new_o"]
            scenario["detection"]  = adj["new_d"]
            scenario["rpn"]        = adj["new_rpn"]
    return scenarios


def expected_names(locked: list[dict]) -> list[str]:
    """Names the saboteur is asked to reproduce: findings whose weakness should still be in the code (B-031).
    Fixed findings and fix candidates may stay out; they remain in `locked` for matching and regression."""
    return [r["failure_mode"] for r in locked if r.get("state", "confirmed") in EXPECTED_STATES]


def previous_names(locked: list[dict]) -> list[str]:
    """Names of findings that were fixed or may be: offered to the saboteur as anchors, to report only if present again."""
    return [r["failure_mode"] for r in locked if r.get("state", "confirmed") in ("fixed", "fix_candidate")]


def find_by_identity(failure: "FailureMode", locked: list[dict]) -> dict | None:
    """The registry row whose identity (code quote, not name) equals the failure's. Only an unambiguous match
    counts: when several rows share the quote, nothing is guessed."""
    key = finding_identity(failure.evidence)
    if key is None:
        return None
    rows = [row for row in locked if row.get("identity_key") == key]
    return rows[0] if len(rows) == 1 else None


def record_scan_outcome(workspace_id: int, scan_id: int | None, failures: list["FailureMode"],
                        locked_before: list[dict], confirm_new: bool = True) -> dict:
    """
    Apply the lifecycle rules after a scan (ADR-019). `failures` carry canonical names.

      seen again:  new -> confirmed · fix_candidate -> confirmed · fixed -> regressed
      not seen:    new / confirmed / regressed -> fix_candidate (shown for confirmation, scores kept)
    Each move applies only if the finding is still in the state the scan started from, so a person's decision
    made while the scan ran is never overwritten. `confirm_new=False` (a repeat display of a cached scan) does
    not count as seeing a new finding again.
    Returns {"new": [...], "confirmed": [...], "regressed": [...], "reconfirmed": [...], "fix_candidates": [...]}.
    """
    before = {row["finding_id"]: row for row in locked_before}
    seen = {f.finding_id for f in failures}
    changes: dict[str, list[str]] = {"new": [], "confirmed": [], "regressed": [], "reconfirmed": [], "fix_candidates": []}

    for f in failures:
        row = before.get(f.finding_id)
        if row is None:
            changes["new"].append(f.failure_mode)
            continue
        key = finding_identity(f.evidence)
        if key and not row.get("identity_key"):
            db.set_identity_key(workspace_id, f.finding_id, key)             # learn the identity of older rows
        state = row.get("state", "confirmed")
        rule = {"new": ("confirmed", "seen again", "confirmed"), "fix_candidate": ("confirmed", "reappeared", "reconfirmed"),
                "fixed": ("regressed", "reported again after a fix", "regressed")}.get(state)
        if rule is None or (state == "new" and not confirm_new):
            continue
        if db.set_scenario_state(workspace_id, f.finding_id, rule[0], scan_id, note=rule[1], only_if_state=state):
            changes[rule[2]].append(f.failure_mode)

    for fid, row in before.items():
        state = row.get("state", "confirmed")
        if fid not in seen and state in FIXABLE_BY_SCAN and db.set_scenario_state(
                workspace_id, fid, "fix_candidate", scan_id, note="not reproduced by this scan", only_if_state=state):
            changes["fix_candidates"].append(row["failure_mode"])
    return changes


def fix_candidates(workspace_id: int) -> list[dict]:
    """Findings waiting for a person to confirm that they are fixed."""
    return [{"failure_mode": r["failure_mode"], "finding_id": r["finding_id"], "severity": r["severity"], "occurrence": r["occurrence"],
             "detection": r["detection"], "rpn": r["rpn"], "since_scan": r["state_scan_id"]}
            for r in db.get_locked_scenarios(workspace_id) if r["state"] == "fix_candidate"]


def find_matching_scenario(
    candidate_name: str,
    candidate_chain: list[str],
    locked: list[dict],
) -> dict | None:
    """
    Embed the candidate failure mode and compare against locked scenario embeddings.
    Returns the best-matching locked dict if cosine similarity >= threshold, else None.
    Skips locked rows that have no embedding (first run had no embedding stored).
    """
    if not locked:
        return None

    embed_model = current_embed_model()
    candidates_with_embedding = [
        row for row in locked
        if row.get("embedding") is not None
        and row.get("embed_model", embed_model) == embed_model
    ]
    if not candidates_with_embedding:
        return None

    candidate_vec = embed_text(_scenario_text(candidate_name, candidate_chain))

    best_score = -1.0
    best_match: dict | None = None
    for row in candidates_with_embedding:
        score = cosine_similarity(candidate_vec, row["embedding"])
        if score > best_score:
            best_score = score
            best_match = row

    if best_score >= _SIMILARITY_THRESHOLD:
        return best_match
    return None


def prepare_registration(failures: list["FailureMode"], locked: list[dict]) -> dict:
    """The embeddings register_new_scenarios needs (these are model calls), so that the writes can run inside a database
    transaction without a network call in the middle (B-060)."""
    embed_model = current_embed_model()
    redo: dict[str, bytes] = {}
    for row in locked:        # locked rows made by a different embedding model (e.g. provider switch)
        if row.get("embedding") is not None and row.get("embed_model", embed_model) != embed_model:
            try:
                redo[row["finding_id"]] = embed_text(_scenario_text(row["failure_mode"], row.get("attack_chain", []))).tobytes()
            except Exception:
                pass  # keep the old embedding; retried on the next scan
    vectors: list[bytes] = []
    for failure in failures:
        try:
            vectors.append(embed_text(_scenario_text(failure.failure_mode, failure.attack_chain)).tobytes())
        except Exception:
            vectors.append(b"")
    return {"embed_model": embed_model, "redo": redo, "vectors": vectors}


def register_new_scenarios(
    workspace_id: int,
    fingerprint: str,
    failures: list["FailureMode"],
    risks: list["RiskScore"],
    locked: list[dict],
    prepared: dict | None = None,
) -> None:
    """
    For each failure mode NOT already in the locked registry, compute an embedding
    and persist it to the scenarios table.  Locked scenarios are left untouched
    (INSERT OR IGNORE in db.upsert_scenario preserves first-run scores).
    *prepared* is prepare_registration()'s result when the caller has already made the embeddings.
    """
    prepared = prepared or prepare_registration(failures, locked)
    embed_model = prepared["embed_model"]
    for finding_id, vec in prepared["redo"].items():
        db.update_scenario_embedding(workspace_id, finding_id, vec, embed_model)

    for failure, risk, embedding_bytes in zip(failures, risks, prepared["vectors"]):
        # Always call upsert — INSERT OR IGNORE means locked ones won't be overwritten
        db.upsert_scenario(
            workspace_id=workspace_id,
            fingerprint=fingerprint,
            failure_mode=failure.failure_mode,
            attack_chain=list(failure.attack_chain),
            severity=risk.severity,
            occurrence=risk.occurrence,
            detection=risk.detection,
            rpn=risk.rpn,
            embedding=embedding_bytes,
            embed_model=embed_model if embedding_bytes else "",
            identity_key=finding_identity(failure.evidence),
            finding_id=failure.finding_id or None,
        )


def clear_registry(workspace_id: int) -> None:
    """Wipe all locked scenarios for this workspace (user-triggered unlock)."""
    db.delete_scenarios(workspace_id)


def scenario_count(workspace_id: int) -> int:
    """Return the number of locked scenarios for this workspace."""
    return db.scenario_count(workspace_id)
