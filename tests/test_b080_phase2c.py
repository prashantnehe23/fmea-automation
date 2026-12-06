"""
B-080 phase 2c — quantum exposure as a separate per-asset rating (engineer, 2026-12-05; ADR-038).

  AC  every quantum-vulnerable asset gets low/medium/high from the harvest-now-decrypt-later rule, with its reasons and migration path
  AC  FMEA register severities are unchanged: the rating never reaches the actuary or any score
"""
import ast
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import memory.db as db
from core import cbom, crypto_exposure, crypto_scan, ontology
from core.workspace import WorkspaceContext
from test_b080_phase2b import project, stored_scan
from test_crypto_scan import load

REPO = load("repo_a")


def asset(inv, algorithm, purpose):
    return next(a for a in inv["assets"] if a["algorithm"] == algorithm and a["purpose"] == purpose)


def rate(inv, context=None):
    """The ratings of an inventory with model context triples for chosen assets: {(algorithm, purpose): {predicate: value}}."""
    inv = dict(inv, context={"status": "ok", "triples": [
        [ontology.entity_uri("CryptoAsset", asset(inv, *key)["id"]), p, v] for key, values in (context or {}).items() for p, v in values.items()]})
    return {(r["algorithm"], r["purpose"]): r for r in crypto_exposure.rate(inv)}


def test_only_quantum_vulnerable_code_assets_are_rated():
    ratings = crypto_exposure.rate(crypto_scan.scan(REPO))
    assert {(r["algorithm"], r["purpose"]) for r in ratings} == {("rsa", "encryption"), ("rsa", "key-material")}
    assert not crypto_exposure.rate(crypto_scan.scan({"a.py": "import hashlib\ndef f(d):\n    return hashlib.sha256(d).digest()\n"}))


def test_without_context_confidentiality_uses_are_medium_and_say_the_basis_is_the_purpose_only():
    ratings = rate(crypto_scan.scan(REPO))
    for r in ratings.values():
        assert r["rating"] == "medium" and r["basis"] == "purpose only" and r["migration"] and r["cites"]


@pytest.mark.parametrize("context,expected", [
    ({"dataLifetime": "long", "exposure": "internet"}, "high"),          # harvest now, decrypt later
    ({"dataLifetime": "long", "exposure": "internal"}, "high"),
    ({"dataLifetime": "long"}, "high"),
    ({"exposure": "internet"}, "high"),
    ({"dataLifetime": "medium", "exposure": "internal"}, "medium"),
    ({"dataLifetime": "short", "exposure": "internet"}, "medium"),
    ({"dataLifetime": "short", "exposure": "offline"}, "low"),
    ({"securityRelevant": "no", "dataLifetime": "long", "exposure": "internet"}, "low"),
])
def test_the_harvest_now_decrypt_later_rule_for_encryption(context, expected):
    inv = crypto_scan.scan(REPO)
    r = rate(inv, {("rsa", "encryption"): context})[("rsa", "encryption")]
    assert r["rating"] == expected and r["basis"] == "with model context" and r["reasons"]


def test_a_signature_is_low_unless_it_protects_a_long_lived_artefact():
    files = {"a.py": "from cryptography.hazmat.primitives.asymmetric import ec\ndef sign(k, d):\n    return ecdsa_sign(k, d)\n"}
    inv = crypto_scan.scan(files)
    assert asset(inv, "ecdsa", "signature")
    assert rate(inv)[("ecdsa", "signature")]["rating"] == "low"
    assert rate(inv, {("ecdsa", "signature"): {"dataLifetime": "short", "exposure": "internet"}})[("ecdsa", "signature")]["rating"] == "low"
    assert rate(inv, {("ecdsa", "signature"): {"dataLifetime": "long"}})[("ecdsa", "signature")]["rating"] == "medium"
    assert rate(inv, {("ecdsa", "signature"): {"dataLifetime": "long", "exposure": "internet"}})[("ecdsa", "signature")]["rating"] == "high"


def test_the_migration_path_matches_the_purpose():
    inv = crypto_scan.scan(REPO)
    encryption = rate(inv)[("rsa", "encryption")]["migration"]
    assert "ML-KEM" in encryption and "re-encrypt" in encryption.lower()
    files = {"a.py": "def sign(k, d):\n    return ecdsa_sign(k, d)\n"}
    assert "ML-DSA" in rate(crypto_scan.scan(files))[("ecdsa", "signature")]["migration"]


def test_the_rating_is_deterministic_and_part_of_the_pipeline_result_and_the_cbom(monkeypatch):
    from core.github_fetcher import file_block
    code = "\n\n".join(file_block(p, t) for p, t in REPO.items())
    a = crypto_scan.scan_for_pipeline(code, None, None, False)
    assert a == crypto_scan.scan_for_pipeline(code, None, None, False)
    assert [r["algorithm"] for r in a["quantum_exposure"]] == ["rsa", "rsa"]
    doc = cbom.to_cbom(a)
    rsa = next(c for c in doc["components"] if c["bom-ref"] == "fmea:algorithm-rsa")
    assert any("quantumExposure=medium" in o["additionalContext"] for o in rsa["evidence"]["occurrences"])
    from test_cbom import validator
    validator().validate(doc)


def test_the_rating_is_valid_ontology_data():
    inv = crypto_scan.scan(REPO)
    inv["quantum_exposure"] = crypto_exposure.rate(inv)
    triples = crypto_scan.to_triples(inv)
    ontology.validate(triples)
    assert any(p == "quantumExposure" and o == "medium" for _, p, o in triples)
    assert tuple(int(x) for x in ontology.load_vocab()["version"].split(".")) >= (0, 4, 0)       # quantumExposure arrived in 0.4.0


def test_register_severities_are_untouched_the_rating_never_reaches_scoring(monkeypatch, tmp_path):
    root = Path(__file__).resolve().parent.parent
    tree = ast.parse((root / "core" / "crypto_exposure.py").read_text(encoding="utf-8"))
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not {m for m in imported if m and (m.startswith("agents") or m in ("core.priority", "core.models", "core.llm"))}
    for path in ("agents/actuary.py", "core/priority.py"):
        assert "quantum" not in (root / path).read_text(encoding="utf-8").lower()
    from core.github_fetcher import file_block
    from test_finding_lifecycle import Harness, failure
    monkeypatch.setenv("FMEA_OSV_LOOKUP", "0")                                  # scoring is the subject here; no advisory lookup
    h = Harness(monkeypatch, tmp_path)
    result = h.scan([failure("Something")], code="\n\n".join(file_block(p, t) for p, t in REPO.items()))
    assert result["crypto_inventory"]["quantum_exposure"]                       # rated high or medium, and yet:
    assert [(r.severity, r.occurrence, r.detection, r.rpn) for r in result["risks"]] == [(8, 5, 5, 200)]   # exactly what the actuary scored


def test_the_exposure_route_serves_the_latest_stored_ratings(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "fmea.db")
    from api.main import app
    client = TestClient(app)
    created = project(client)
    assert client.get(f"/api/projects/{created['id']}/crypto/exposure").status_code == 409
    inv = crypto_scan.scan(REPO)
    inv["quantum_exposure"] = crypto_exposure.rate(inv)
    stored_scan(created["id"], inv)
    body = client.get(f"/api/projects/{created['id']}/crypto/exposure").json()
    assert {r["rating"] for r in body["quantum_exposure"]} == {"medium"}
    from api.policy import POLICY
    assert POLICY[("GET", "/api/projects/{project_id}/crypto/exposure")] == "read"
