"""B-087 part 2 (ADR-040, ADR-041): the registry and a stored scan export as triples, Turtle and JSON-LD.

Runs the real pipeline with scripted agents (the B-031 harness). Chains do not exist yet (B-079), so none are exported.
"""
import json
import re

import pytest

import memory.db as db
from api.schemas import serialize_result
from core.ontology import finding_uri, registry_triples, scan_triples, to_jsonld, to_triples, to_turtle, validate
from test_finding_lifecycle import Harness, failure

Q1 = "src/a.py:3 `os.system('ping ' + request.args['host'])`"
Q2 = "src/b.py:9 `eval(request.args['expression'])`"
ID = re.compile(r"^fmea:finding-f_[0-9a-f]{16}$")


def run(monkeypatch, tmp_path):
    """A fresh database, one scan of three findings (two share a name), and its stored form."""
    h = Harness(monkeypatch, tmp_path)
    first = h.scan([failure("Dup", Q1), failure("Dup", Q2), failure("Other", "src/c.py:1 `pickle.loads(request.data)`")])
    stored = json.loads(json.dumps(serialize_result(first), default=str))
    rows = db.get_locked_scenarios(first["workspace_id"])
    return stored, rows


def exports(triples):
    return to_triples(triples), to_turtle(triples), to_jsonld(triples)


def test_every_registry_finding_exports_under_its_id_in_all_three_formats(monkeypatch, tmp_path):
    _, rows = run(monkeypatch, tmp_path)
    triples = registry_triples(rows)
    validate(triples)
    assert len(rows) == 3
    for r in rows:
        assert (finding_uri(r["finding_id"]), "severity", r["severity"]) in triples
        assert (finding_uri(r["finding_id"]), "label", r["failure_mode"]) in triples
    assert {s for s, _, _ in triples} == {finding_uri(r["finding_id"]) for r in rows}      # same name, distinct URIs
    for out in exports(triples):
        assert all(finding_uri(r["finding_id"]) in out for r in rows)
    assert all(ID.match(s) for s, _, _ in triples)


def test_every_finding_of_a_stored_scan_exports_with_its_child_records(monkeypatch, tmp_path):
    stored, rows = run(monkeypatch, tmp_path)
    states = {r["finding_id"]: r["state"] for r in rows}
    triples = scan_triples(stored, states)
    validate(triples)
    for f in stored["failures"]:
        uri = finding_uri(f["finding_id"])
        risk = next(r for r in stored["risks"] if r["finding_id"] == f["finding_id"])
        assert (uri, "severity", risk["severity"]) in triples
        assert (uri, "occurrence", risk["occurrence"]) in triples
        assert (uri, "detectability", risk["detection"]) in triples
        assert (uri, "lifecycleState", states[f["finding_id"]]) in triples
    assert not any(p == "rootCauseDomain" for _, p, _ in triples)       # 'unclassified' names no domain
    assert {s for s, _, _ in triples} == {finding_uri(f["finding_id"]) for f in stored["failures"]}


def test_scan_and_registry_agree_on_finding_identity(monkeypatch, tmp_path):
    stored, rows = run(monkeypatch, tmp_path)
    states = {r["finding_id"]: r["state"] for r in rows}
    scan, registry = set(scan_triples(stored, states)), set(registry_triples(rows))
    assert {s for s, _, _ in scan} == {s for s, _, _ in registry}
    assert scan == registry          # no root cause is named in this fixture, and the registry rows carry none


def test_a_named_root_cause_domain_is_exported(monkeypatch, tmp_path):
    stored, _ = run(monkeypatch, tmp_path)
    stored["root_causes"][0]["primary"] = "security"
    fid = stored["root_causes"][0]["finding_id"]
    assert (finding_uri(fid), "rootCauseDomain", "security") in scan_triples(stored)


def test_a_finding_without_scores_still_exports(monkeypatch, tmp_path):
    stored, _ = run(monkeypatch, tmp_path)
    stored["risks"] = []
    triples = scan_triples(stored)
    validate(triples)
    assert {p for _, p, _ in triples} == {"label"}


def test_identical_runs_give_byte_identical_exports(monkeypatch, tmp_path):
    """Two independent databases, the same scan: identical Turtle, JSON-LD and triples, for the registry and the scan."""
    outputs = []
    for n in (1, 2):
        d = tmp_path / str(n)
        d.mkdir()
        stored, rows = run(monkeypatch, d)
        outputs.append((exports(registry_triples(rows)), exports(scan_triples(stored, {r["finding_id"]: r["state"] for r in rows}))))
    assert outputs[0] == outputs[1]
    assert outputs[0][0][1].startswith("@prefix fmea:") and len(outputs[0][0][1]) > 200


def test_registry_export_is_independent_of_row_order(monkeypatch, tmp_path):
    _, rows = run(monkeypatch, tmp_path)
    assert exports(registry_triples(rows)) == exports(registry_triples(list(reversed(rows))))


def test_exports_parse_as_rdf_and_agree(monkeypatch, tmp_path):
    import rdflib
    from rdflib.compare import isomorphic
    _, rows = run(monkeypatch, tmp_path)
    triples = registry_triples(rows)
    ttl, jld = rdflib.Graph(), rdflib.Graph()
    ttl.parse(data=to_turtle(triples), format="turtle")
    jld.parse(data=to_jsonld(triples), format="json-ld")
    assert isomorphic(ttl, jld) and len(ttl) > len(rows) * 4


def test_a_stored_scan_export_parses_as_rdf_and_agrees(monkeypatch, tmp_path):
    import rdflib
    from rdflib.compare import isomorphic
    stored, rows = run(monkeypatch, tmp_path)
    stored["root_causes"][0]["primary"] = "security"
    triples = scan_triples(stored, {r["finding_id"]: r["state"] for r in rows})
    ttl, jld = rdflib.Graph(), rdflib.Graph()
    ttl.parse(data=to_turtle(triples), format="turtle")
    jld.parse(data=to_jsonld(triples), format="json-ld")
    assert isomorphic(ttl, jld) and any(p == "rootCauseDomain" for _, p, _ in triples)


def test_a_rescan_into_the_same_registry_exports_byte_identical_turtle(monkeypatch, tmp_path):
    """The first rescan confirms 'new' findings (ADR-019), a real state change; after that identical rescans change nothing."""
    h = Harness(monkeypatch, tmp_path)
    found = [failure("Dup", Q1), failure("Other", Q2)]
    ws = h.scan(found)["workspace_id"]
    def export():
        return exports(registry_triples(db.get_locked_scenarios(ws)))
    new = registry_triples(db.get_locked_scenarios(ws))
    h.scan(list(reversed(found)), code="code v2")                       # same findings, found again, in another order
    confirmed = export()
    assert {t for t in new if t[1] != "lifecycleState"} == {t for t in registry_triples(db.get_locked_scenarios(ws)) if t[1] != "lifecycleState"}
    h.scan(found, code="code v3")
    assert export() == confirmed
    assert '"confirmed"' in confirmed[1] and '"new"' not in confirmed[1]


def test_export_time_is_linear_not_quadratic():
    """5,000 findings took 6.9 s with the per-entity row scan and 0.12 s grouped; the bound sits between the two."""
    import time
    rows = [{"finding_id": f"f_{i:016x}", "failure_mode": f"F{i}", "severity": 8, "occurrence": 5, "detection": 4, "state": "new"}
            for i in range(5000)]
    triples = registry_triples(rows)
    start = time.perf_counter()
    to_turtle(triples)
    to_jsonld(triples)
    assert time.perf_counter() - start < 3
