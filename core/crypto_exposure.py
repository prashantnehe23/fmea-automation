"""core/crypto_exposure.py — B-080 phase 2c (ADR-038, decided by the engineer 2026-12-05): quantum exposure as a separate rating.

For each use of a quantum-vulnerable public-key algorithm, a low / medium / high rating from the harvest-now-decrypt-later
rule, with its reasons and a migration path. It is shown beside the inventory and in the CBOM. It never reaches the FMEA
register: no score, severity or priority is read or changed here (revisit after pilots).

The rule. Confidentiality uses (encryption, key exchange, key material): traffic recorded today can be decrypted once a
quantum computer exists, so the base is medium; long-lived data raises it, an internet-exposed place raises it, short-lived
data or an offline place lowers it, a use the model judged not security relevant is low. A signature cannot be harvested:
the base is low; it matters only for something that must stay trustworthy for a long time (long-lived: medium; long-lived
and internet-facing: high). Without the model's context the rating rests on the purpose alone and says so.
"""
from __future__ import annotations

from core import ontology

LEVELS = ["low", "medium", "high"]
_CONFIDENTIALITY = {"encryption", "key-exchange", "key-material"}
_MIGRATION = {
    "confidentiality": "Move to a hybrid construction (RFC 9180 HPKE, or ML-KEM from FIPS 203 combined with the classical algorithm) "
                       "while the transition lasts, and re-encrypt data that must stay secret for years.",
    "signature": "Use post-quantum signatures (ML-DSA, FIPS 204, or SLH-DSA, FIPS 205) for artefacts that must stay trustworthy for a long time.",
}


def _context(inventory: dict, vocab: dict) -> dict[str, dict]:
    context: dict[str, dict] = {}
    for subject, predicate, value in (inventory.get("context") or {}).get("triples", []):
        context.setdefault(subject, {})[predicate] = value
    return context


def rate(inventory: dict, vocab: dict | None = None) -> list[dict]:
    """The rating of every quantum-vulnerable code asset, sorted. Same inventory, same answer."""
    vocab = vocab or ontology.load_vocab()
    table = vocab["crypto_standards"]["algorithms"]
    context = _context(inventory, vocab)
    out = []
    for asset in inventory.get("assets", []):
        if asset["source"] != "code" or not table[asset["algorithm"]]["quantum_vulnerable"]:
            continue
        ctx = context.get(ontology.entity_uri("CryptoAsset", asset["id"], vocab), {})
        signature = asset["purpose"] == "signature"
        reasons, score = [], 0 if signature else 1
        lifetime, exposure = ctx.get("dataLifetime"), ctx.get("exposure")
        if signature:
            if lifetime == "long":
                score += 1
                reasons.append("it protects something that must stay trustworthy for a long time")
                if exposure == "internet":
                    score += 1
                    reasons.append("and it is internet-facing")
            else:
                reasons.append("a signature cannot be recorded now and forged later")
        else:
            reasons.append("traffic recorded today can be decrypted once a quantum computer exists")
            if lifetime == "long":
                score += 1
                reasons.append("the data it protects must stay secret for a long time")
            elif lifetime == "short":
                score -= 1
                reasons.append("the data it protects loses its value quickly")
            if exposure == "internet":
                score += 1
                reasons.append("the place is exposed to the internet")
            elif exposure == "offline":
                score -= 1
                reasons.append("the place is offline")
        if ctx.get("securityRelevant") == "no":
            score = 0
            reasons.append("the model judged this use not security relevant")
        out.append({"asset": asset["id"], "file": asset["file"], "line": asset["line"], "algorithm": asset["algorithm"],
                    "purpose": asset["purpose"], "rating": LEVELS[max(0, min(2, score))], "reasons": reasons,
                    "basis": "with model context" if ctx else "purpose only",
                    "migration": _MIGRATION["signature" if signature else "confidentiality"], "cites": table[asset["algorithm"]]["cites"]})
    return sorted(out, key=lambda r: (r["file"], r["line"], r["asset"]))
