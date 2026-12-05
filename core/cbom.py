"""core/cbom.py — B-080 phase 1 (ADR-038 sub-decision, 2026-12-05): CBOM export per scan.

CycloneDX 1.6 JSON (the CBOM profile, ECMA-424), written by hand: one `cryptographic-asset` component per algorithm,
with an occurrence (file, line) for every use, and one `library` component per crypto dependency. Every `bom-ref` is
the entity's `fmea:` URI, so the export maps back to the ontology (docs/ontology/fmea.vocab.json, mappings.cbom).
Deterministic: no timestamp, sorted components, a serial number derived from the content.
"""
from __future__ import annotations

import json
import uuid

from core import ontology

_FUNCTIONS = {"encryption": ["decrypt", "encrypt"], "hash": ["digest"], "kdf": ["keyderive"], "key-exchange": ["keygen"],
              "key-material": ["keygen"], "signature": ["sign", "verify"]}
_PURL = {"pypi": "pkg:pypi/{n}", "npm": "pkg:npm/{n}", "nuget": "pkg:nuget/{n}", "go": "pkg:golang/{n}"}


def _purl(ecosystem: str, name: str) -> str:
    if ecosystem == "maven":
        group, _, artifact = name.partition(":")
        return f"pkg:maven/{group}/{artifact}"
    return _PURL[ecosystem].format(n=name.replace("@", "%40"))


def to_cbom(inventory: dict, project: str = "scanned-repository", vocab: dict | None = None, version: str | None = None) -> dict:
    vocab = vocab or ontology.load_vocab()
    context: dict[str, dict] = {}                       # model context triples (B-080 phase 2a), by asset URI
    for subject, predicate, value in (inventory.get("context") or {}).get("triples", []):
        context.setdefault(subject, {})[predicate] = value
    for rating in inventory.get("quantum_exposure", []):                  # B-080 phase 2c: a separate rating, shown beside each use
        context.setdefault(ontology.entity_uri("CryptoAsset", rating["asset"], vocab), {})["quantumExposure"] = rating["rating"]
    table = vocab["crypto_standards"]["algorithms"]
    components = []
    for key in sorted({a["algorithm"] for a in inventory["assets"] if a["algorithm"]}):
        uses = sorted((a for a in inventory["assets"] if a["algorithm"] == key), key=lambda a: a["id"])
        spec = table[key]
        props = {"primitive": spec["primitive"]}
        functions = sorted({f for a in uses for f in _FUNCTIONS.get(a["purpose"], [])})
        if functions:
            props["cryptoFunctions"] = functions
        if spec["quantum_vulnerable"]:
            props["nistQuantumSecurityLevel"] = 0
        components.append({
            "type": "cryptographic-asset", "bom-ref": ontology.entity_uri("Algorithm", key, vocab), "name": spec["label"],
            "cryptoProperties": {"assetType": "algorithm", "algorithmProperties": props},
            "evidence": {"occurrences": [{"location": a["file"], "line": line, "symbol": a["symbol"],
                                          "additionalContext": f"{a['purpose']}; {a['status']}; fmea:cryptoasset-{a['id']}" + "".join(
                                             f"; {p}={v}" for p, v in sorted(context.get(ontology.entity_uri("CryptoAsset", a["id"], vocab), {}).items()))}
                                         for a in uses for line in a["lines"]]},
            "properties": [{"name": "fmea:standardStatus", "value": spec["status"]}]
                          + [{"name": "fmea:cites", "value": c} for c in spec["cites"]]})
    for a in sorted((a for a in inventory["assets"] if a["library"]), key=lambda a: a["id"]):
        components.append({"type": "library", "bom-ref": ontology.entity_uri("CryptoAsset", a["id"], vocab), "name": a["library"],
                           "purl": _purl(a["ecosystem"], a["library"]),
                           "evidence": {"occurrences": [{"location": a["file"], "line": line} for line in a["lines"]]},
                           "properties": [{"name": "fmea:source", "value": "dependency"}]})
    components.sort(key=lambda c: c["bom-ref"])
    vulnerabilities = sorted(({"id": vid, "source": {"name": "OSV", "url": f"https://osv.dev/vulnerability/{vid}"},
                               "affects": [{"ref": ontology.entity_uri("CryptoAsset", adv["asset"], vocab)}]}
                              for adv in (inventory.get("enrichment") or {}).get("advisories", []) for vid in adv["ids"]),
                             key=lambda v: (v["id"], v["affects"][0]["ref"]))
    subject = {"type": "application", "name": project, "bom-ref": "fmea:scanned-subject"}
    if version:
        subject["version"] = version
    body = {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
            "metadata": {"component": subject,
                         "tools": {"components": [{"type": "application", "name": "fmea-automation crypto_scan", "version": vocab["version"]}]},
                         "properties": [{"name": "fmea:vocabularyVersion", "value": vocab["version"]}]},
            "components": components}
    if vulnerabilities:
        body["vulnerabilities"] = vulnerabilities
    digest = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(body, sort_keys=True))
    return {**body, "serialNumber": f"urn:uuid:{digest}"}


def dumps(cbom: dict) -> str:
    return json.dumps(cbom, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
