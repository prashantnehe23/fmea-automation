"""
B-080 phase 1 — CBOM export per scan (ADR-038 sub-decision: CycloneDX 1.6 JSON, hand-written, schema-checked).

  AC  every export validates against the official CycloneDX 1.6 JSON schema (vendored in tests/fixtures/cyclonedx)
  AC  the export is mapped to fmea: crypto types and carries file:line for every use
"""
import json
from pathlib import Path

import jsonschema
import pytest
from referencing import Registry, Resource

from core import cbom, crypto_scan, ontology
from test_crypto_scan import load

SCHEMAS = Path(__file__).parent / "fixtures" / "cyclonedx"
BOM_SCHEMA = json.loads((SCHEMAS / "bom-1.6.schema.json").read_text(encoding="utf-8"))


def validator():
    registry = Registry()
    for path in SCHEMAS.glob("*.schema.json"):
        doc = json.loads(path.read_text(encoding="utf-8"))
        registry = registry.with_resource(path.name, Resource.from_contents(doc))
        registry = registry.with_resource(doc["$id"], Resource.from_contents(doc))
    return jsonschema.Draft7Validator(BOM_SCHEMA, registry=registry)


@pytest.mark.parametrize("repo", ["repo_a", "repo_b"])
def test_the_export_validates_against_the_official_cyclonedx_schema(repo):
    doc = cbom.to_cbom(crypto_scan.scan(load(repo)))
    assert doc["specVersion"] == "1.6" and doc["components"]
    validator().validate(doc)


def test_the_schema_check_has_teeth():
    doc = cbom.to_cbom(crypto_scan.scan(load("repo_a")))
    doc["components"][0]["cryptoProperties"]["assetType"] = "not-a-type"
    with pytest.raises(jsonschema.ValidationError):
        validator().validate(doc)


def test_every_use_is_an_occurrence_with_file_and_line_and_refs_are_fmea_uris():
    inv = crypto_scan.scan(load("repo_a"))
    doc = cbom.to_cbom(inv)
    refs = [c["bom-ref"] for c in doc["components"]]
    assert refs == sorted(refs) and len(set(refs)) == len(refs)
    assert all(r.startswith("fmea:algorithm-") or r.startswith("fmea:cryptoasset-") for r in refs)
    occurrences = {(c["name"], o["location"], o["line"]) for c in doc["components"] for o in c["evidence"]["occurrences"]}
    expected = {((a["algorithm"] and ontology.load_vocab()["crypto_standards"]["algorithms"][a["algorithm"]]["label"]) or a["library"], a["file"], l)
                for a in inv["assets"] for l in a["lines"]}
    assert occurrences == expected
    md5 = next(c for c in doc["components"] if c["bom-ref"] == "fmea:algorithm-md5")
    assert {"name": "fmea:standardStatus", "value": "deprecated"} in md5["properties"]
    rsa = next(c for c in doc["components"] if c["bom-ref"] == "fmea:algorithm-rsa")
    assert rsa["cryptoProperties"]["algorithmProperties"]["nistQuantumSecurityLevel"] == 0
    assert {"name": "fmea:cites", "value": "NIST IR 8547"} in rsa["properties"]


def test_the_export_is_byte_deterministic_whatever_the_file_order():
    files = load("repo_b")
    a = cbom.dumps(cbom.to_cbom(crypto_scan.scan(files)))
    b = cbom.dumps(cbom.to_cbom(crypto_scan.scan(dict(reversed(list(files.items()))))))
    assert a == b and json.loads(a)["serialNumber"].startswith("urn:uuid:")


def test_the_cbom_mapping_is_recorded_in_the_ontology_and_every_ref_is_an_ontology_entity():
    vocab = ontology.load_vocab()
    assert vocab["mappings"]["cbom"]["status"] == "implemented" and "CycloneDX 1.6" in vocab["mappings"]["cbom"]["format"]
    for c in cbom.to_cbom(crypto_scan.scan(load("repo_a")))["components"]:
        assert ontology._class_of(c["bom-ref"], vocab) in ("Algorithm", "CryptoAsset")
