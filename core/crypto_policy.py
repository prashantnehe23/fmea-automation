"""core/crypto_policy.py — B-080 phase 2b (ADR-038 decision 5): the per-project cryptographic agility policy.

{"allowed_algorithms": [algorithm ids] | null, "require_pq_for_new_data": bool}. Checked on every scan against the
deterministic inventory. A violation is a finding; nothing is blocked here (the pull-request gate is separate).
"""
from __future__ import annotations

from core import ontology

KEYS = {"allowed_algorithms", "require_pq_for_new_data"}
_NEW = {"added", "deprecated_appeared", "algorithm_changed"}
_NEW_DATA_PURPOSES = {"encryption", "key-exchange"}


def validate(policy, vocab: dict | None = None) -> dict | None:
    """The policy cleaned up, or ValueError with a plain message. None or {} means no policy."""
    if policy in (None, {}):
        return None
    table = (vocab or ontology.load_vocab())["crypto_standards"]["algorithms"]
    if not isinstance(policy, dict) or set(policy) - KEYS:
        raise ValueError(f"A policy has only these fields: {', '.join(sorted(KEYS))}.")
    allowed = policy.get("allowed_algorithms")
    if allowed is not None:
        if not isinstance(allowed, list) or not allowed or not all(isinstance(a, str) for a in allowed):
            raise ValueError("allowed_algorithms must be a non-empty list of algorithm ids, or null to allow all.")
        unknown = sorted(set(allowed) - set(table))
        if unknown:
            raise ValueError(f"Unknown algorithm id(s): {', '.join(unknown)}. Known ids: {', '.join(sorted(table))}.")
        allowed = sorted(set(allowed))
    require = policy.get("require_pq_for_new_data", False)
    if not isinstance(require, bool):
        raise ValueError("require_pq_for_new_data must be true or false.")
    return {"allowed_algorithms": allowed, "require_pq_for_new_data": require}


def findings(inventory: dict, policy: dict | None, vocab: dict | None = None) -> list[dict]:
    if not policy:
        return []
    table = (vocab or ontology.load_vocab())["crypto_standards"]["algorithms"]
    out = []
    allowed = policy.get("allowed_algorithms")
    for asset in inventory["assets"]:
        if asset["source"] == "code" and allowed is not None and asset["algorithm"] not in allowed:
            out.append(_finding(asset, f"{table[asset['algorithm']]['label']} is not in this project's list of allowed algorithms"))
    if policy.get("require_pq_for_new_data"):
        by_id = {a["id"]: a for a in inventory["assets"]}
        for change in inventory.get("drift", []):
            asset = by_id.get(change["asset"])
            if (asset and change["change"] in _NEW and asset["source"] == "code" and table[asset["algorithm"]]["quantum_vulnerable"]
                    and asset["purpose"] in _NEW_DATA_PURPOSES):
                out.append(_finding(asset, f"New use of quantum-vulnerable {table[asset['algorithm']]['label']} for {asset['purpose']}, "
                                           "but this project requires post-quantum algorithms for new data"))
    return out


def _finding(asset: dict, title: str) -> dict:
    return {"kind": "policy-violation", "file": asset["file"], "line": asset["line"], "symbol": asset["symbol"],
            "algorithm": asset["algorithm"], "status": asset["status"], "cites": asset["cites"], "title": title}
