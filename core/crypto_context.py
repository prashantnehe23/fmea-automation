"""core/crypto_context.py — B-080 phase 2 (ADR-038 decision 1): the model's context pass over the crypto inventory.

The deterministic scan (core/crypto_scan.py) decides what exists. The model is asked only for context about assets that
scan found: how long the protected data must stay secret, how exposed the place is, whether the use is security
relevant. It answers in triples; each one is checked against the ontology and must be about an asset the scan produced.
The model never creates an asset, an algorithm or a finding. Code is sent inside B-091 code blocks.
"""
from __future__ import annotations

import json
import logging

from core import ontology
from core.llm import call_llm, extract_json_text
from core.untrusted import code_block

_log = logging.getLogger(__name__)

MAX_ASSETS = 40
EXCERPT_LINES = 8
PREDICATES = ("dataLifetime", "exposure", "securityRelevant")


def candidates(inventory: dict, vocab: dict) -> list[dict]:
    """Code assets worth asking about: quantum-vulnerable public-key uses and deprecated primitives, at most MAX_ASSETS."""
    table = vocab["crypto_standards"]["algorithms"]
    wanted = [a for a in inventory.get("assets", []) if a["source"] == "code"
              and (a["status"] == "deprecated" or table[a["algorithm"]]["quantum_vulnerable"])]
    return sorted(wanted, key=lambda a: a["id"])[:MAX_ASSETS]


def _excerpt(files: dict[str, str], asset: dict) -> str:
    lines = files.get(asset["file"], "").splitlines()
    first, last = max(1, asset["line"] - EXCERPT_LINES), min(len(lines), asset["line"] + EXCERPT_LINES)
    return "\n".join(f"{n}| {lines[n - 1]}" for n in range(first, last + 1))


def build_prompt(files: dict[str, str], assets: list[dict], vocab: dict) -> str:
    uris = {a["id"]: ontology.entity_uri("CryptoAsset", a["id"], vocab) for a in assets}
    listing = "\n".join(f"- {uris[a['id']]}: {vocab['crypto_standards']['algorithms'][a['algorithm']]['label']} used for "
                        f"{a['purpose']} at {a['file']}:{a['line']}" for a in assets)
    sections = "\n\n".join(f"===== {uris[a['id']]} ({a['file']}) =====\n{_excerpt(files, a)}" for a in assets)
    values = {p: vocab["vocabularies"][vocab["predicates"][p]["range"][6:]]["values"] for p in PREDICATES}
    return f"""You are reviewing cryptographic uses that a static scan already found in a codebase you are authorised to assess.
For each asset below, give context a scanner cannot: how long the data it protects must stay secret, how exposed the
place is, and whether the use protects anything security relevant (for example a hash used only as a cache key is not).

Assets (identifiers are fixed; do not add or rename any):
{listing}

Answer with a JSON array of triples [subject, predicate, object] and nothing else. Allowed predicates and values:
- dataLifetime: {', '.join(values['dataLifetime'])}
- exposure: {', '.join(values['exposure'])}
- securityRelevant: {', '.join(values['securityRelevant'])}
Use the asset identifier exactly as listed as the subject. One triple per predicate per asset; skip what you cannot tell.

{code_block('excerpts', sections)}
"""


def run(files: dict[str, str], inventory: dict, vocab: dict | None = None) -> dict:
    """The context triples for an inventory. A failed or unreadable model answer degrades to no context; a spend stop,
    a provider block or a replay miss is not swallowed (it propagates from the call or from the stage's span)."""
    from core.budget import BudgetReached
    from core.provider_block import ProviderBlocked
    vocab = vocab or ontology.load_vocab()
    assets = candidates(inventory, vocab)
    out = {"status": "skipped", "asked": len(assets), "kept": 0, "dropped": 0, "triples": []}
    if not assets:
        return out
    known = {ontology.entity_uri("CryptoAsset", a["id"], vocab) for a in assets}
    try:
        raw = json.loads(extract_json_text(call_llm(build_prompt(files, assets, vocab), max_tokens=3000)))
        if not isinstance(raw, list):
            raise ValueError("not a list")
    except (BudgetReached, ProviderBlocked):
        raise
    except Exception as exc:
        _log.warning("crypto context pass gave no usable answer: %s", type(exc).__name__)
        return {**out, "status": "unusable"}
    seen, kept, dropped = set(), [], 0
    for item in raw:
        try:
            s, p, o = item
            triple = (s, p, o)
            if p not in PREDICATES or s not in known or (s, p) in seen:
                raise ontology.OntologyError("not an allowed triple")
            ontology.validate([triple], vocab)
        except (ValueError, TypeError):
            dropped += 1
            continue
        seen.add((s, p))
        kept.append([s, p, o])
    return {**out, "status": "ok", "kept": len(kept), "dropped": dropped, "triples": sorted(kept)}
