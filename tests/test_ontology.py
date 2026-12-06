"""B-087 part 1 (ADR-040): FMEA ontology vocabulary, validator and serializers on fixture data.

Real-registry export and B-061 finding ids are part 2 (not tested here).
"""
import copy
import json
from pathlib import Path

import pytest

from core import ontology
from core.ontology import OntologyError, entity_uri, finding_uri, to_jsonld, to_triples, to_turtle, validate

LOCK = Path(ontology.VOCAB_PATH).with_name("VERSIONS.lock")
QUOTE = "subprocess.call(user_input, shell=True)"
FID = "f_0123456789abcdef"


def fixture_abox():
    f = finding_uri(FID)
    loc = entity_uri("CodeLocation", "app_py_12")
    ev = entity_uri("Evidence", "e1")
    comp = entity_uri("Component", "api")
    return [
        (f, "label", 'Shell injection "quoted"\nnewline'),
        (f, "severity", 9), (f, "occurrence", 4), (f, "detectability", 6),
        (f, "rootCauseDomain", "security"), (f, "lifecycleState", "confirmed"),
        (f, "foundAt", loc), (f, "affects", comp), (f, "hasEvidence", ev),
        (f, "precondition", "path-controlled"),
        (loc, "file", "app.py"), (loc, "line", 12),
        (ev, "quote", QUOTE),
        (entity_uri("Chain", "c1"), "hasStep", f),
        (entity_uri("Chain", "c1"), "confidence", 0.75),
    ]


# --- vocabulary versioned as code (criterion: versioned, changes only via PR with tests green) ---

def test_vocab_matches_the_latest_version_lock_entry():
    """Changing the vocabulary (or a resolved controlled vocabulary) without adding a new version line fails CI."""
    vocab = ontology.load_vocab()
    entries = [line.split() for line in LOCK.read_text().splitlines() if line.strip()]
    assert entries[-1] == [vocab["version"], ontology.vocab_digest(vocab)]


def test_version_lock_versions_are_unique_and_increasing():
    versions = [tuple(int(p) for p in line.split()[0].split(".")) for line in LOCK.read_text().splitlines() if line.strip()]
    assert versions == sorted(set(versions))


def test_vocab_defines_every_adr_040_type():
    assert set(ontology.load_vocab()["classes"]) >= {
        "Project", "Workspace", "Component", "CodeLocation", "TrustBoundary", "DataStore", "Secret",
        "Finding", "Chain", "Detection", "TelemetryEvent", "Incident", "Remediation", "Evidence"}


def test_vocab_is_self_consistent():
    vocab = ontology.load_vocab()
    for name, pred in vocab["predicates"].items():
        assert all(d == "*" or d in vocab["classes"] for d in pred["domain"]), name
        r = pred["range"]
        assert r in vocab["classes"] or r in vocab["datatypes"] or r.removeprefix("vocab:") in vocab["vocabularies"], name


def test_adr037_vocabulary_is_final_with_the_hyphenated_trust_boundary_term():
    """B-079 (a): ADR-037 is Accepted, so the precondition/effect vocabulary is no longer provisional."""
    vocab = ontology.load_vocab()
    values = vocab["vocabularies"]["precondition_effect"]
    assert "provisional" not in values and "provisional" not in vocab["predicates"]["precondition"]
    assert "trust-boundary" in values["values"] and "trust_boundary" not in values["values"]


def test_controlled_vocabularies_come_from_existing_sources():
    from core import findings, root_cause
    vocab = ontology.load_vocab()
    assert vocab["vocabularies"]["lifecycle_state"]["values"] == sorted(findings.STATES)
    assert vocab["vocabularies"]["root_cause_domain"]["values"] == sorted(d["id"] for d in root_cause.domains())


# --- validator (criterion: validation rejects a triple violating the type system) ---

@pytest.mark.parametrize("triple, message", [
    (("fmea:widget-1", "label", "x"), "unknown type"),
    (("not-a-uri", "label", "x"), "malformed"),
    (("http://example.com/f", "label", "x"), "malformed"),
    (("fmea:finding-abc", "colour", "red"), "unknown predicate"),
    (("fmea:component-a", "severity", 5), "domain"),
    (("fmea:finding-abc", "severity", 11), "range"),
    (("fmea:finding-abc", "severity", 0), "range"),
    (("fmea:finding-abc", "severity", True), "range"),
    (("fmea:finding-abc", "severity", "high"), "range"),
    (("fmea:finding-abc", "rootCauseDomain", "astrology"), "range"),
    (("fmea:finding-abc", "lifecycleState", "done"), "range"),
    (("fmea:finding-abc", "precondition", "teleport"), "range"),
    (("fmea:finding-abc", "foundAt", "fmea:component-a"), "range"),
    (("fmea:finding-abc", "foundAt", "somewhere"), "range"),
    (("fmea:chain-1", "confidence", 1.5), "range"),
    (("fmea:finding-abc", "label"), "triple"),
])
def test_validator_rejects_type_violations(triple, message):
    with pytest.raises(OntologyError, match=message):
        validate([triple])


def test_validator_accepts_the_fixture_and_reports_every_violation():
    validate(fixture_abox())
    with pytest.raises(OntologyError) as exc:
        validate([("fmea:finding-a", "severity", 99), ("fmea:finding-a", "colour", 1)])
    assert "range" in str(exc.value) and "unknown predicate" in str(exc.value)


def test_serializers_refuse_invalid_triples():
    bad = [("fmea:finding-a", "severity", 99)]
    for fn in (to_triples, to_turtle, to_jsonld):
        with pytest.raises(OntologyError):
            fn(bad)


def test_added_domain_and_state_values_are_accepted_only_when_in_the_vocabulary():
    vocab = ontology.load_vocab()
    triple = [("fmea:finding-a", "rootCauseDomain", "compliance")]
    with pytest.raises(OntologyError):
        validate(triple, vocab)
    extended = copy.deepcopy(vocab)
    extended["vocabularies"]["root_cause_domain"]["values"].append("compliance")
    validate(triple, extended)


# --- finding_uri seam ---

def test_finding_uri_is_stable_and_typed():
    uri = finding_uri(FID)
    assert uri == "fmea:finding-" + FID == finding_uri(FID)         # the B-061 id (ADR-041) is the URI token
    assert uri.startswith("fmea:finding-")
    validate([(uri, "label", "x")])


@pytest.mark.parametrize("bad", ["", "return x", "f_ABC", "f_0123456789abcdef\n", None, "f_0123456789abcdef/x"])
def test_finding_uri_refuses_anything_but_a_finding_id(bad):
    with pytest.raises(ValueError):
        finding_uri(bad)


def test_finding_uri_is_the_b061_seam_and_the_todo_is_gone():
    assert "TODO(B-061)" not in Path(ontology.__file__).read_text()


def test_entity_uri_rejects_unknown_types_and_malformed_ids():
    with pytest.raises(OntologyError):
        entity_uri("Widget", "a")
    with pytest.raises(OntologyError):
        entity_uri("Component", "has space")


# --- serializers (determinism on fixtures; real-registry determinism is part 2) ---

def test_serializers_are_byte_identical_for_identical_input_in_any_order():
    abox = fixture_abox()
    shuffled = list(reversed(abox)) + abox[:3]                 # reordered and duplicated
    for fn in (to_triples, to_turtle, to_jsonld):
        assert fn(abox) == fn(shuffled)
        assert isinstance(fn(abox), str) and fn(abox).endswith("\n")


def test_turtle_shape():
    ttl = to_turtle(fixture_abox())
    assert ttl.startswith("@prefix fmea: <urn:fmea:> .\n")
    assert 'fmea:label "Shell injection \\"quoted\\"\\nnewline"' in ttl
    assert "fmea:severity 9" in ttl
    assert "fmea:confidence 0.75e0" in ttl
    assert "a fmea:Finding" in ttl and "a fmea:CodeLocation" in ttl     # object-only entities are typed too


def test_jsonld_shape():
    doc = json.loads(to_jsonld(fixture_abox()))
    assert doc["@context"] == {"fmea": "urn:fmea:"}
    finding = next(n for n in doc["@graph"] if n["@type"] == "fmea:Finding")
    assert finding["fmea:severity"] == 9
    assert finding["fmea:foundAt"] == {"@id": "fmea:codelocation-app_py_12"}


def test_triples_text_is_one_sorted_line_per_triple():
    lines = to_triples(fixture_abox()).splitlines()
    assert lines == sorted(lines) and len(lines) == len(set(fixture_abox()))


def test_empty_abox_serializes_without_error():
    assert to_triples([]) == ""
    assert json.loads(to_jsonld([]))["@graph"] == []
    assert to_turtle([]).startswith("@prefix")


# --- criterion: adding a root-cause domain changes no instance records ---

def test_adding_a_domain_changes_no_instance_output(tmp_path):
    vocab = ontology.load_vocab()
    extended = copy.deepcopy(vocab)
    extended["vocabularies"]["root_cause_domain"]["values"].append("compliance")
    abox = fixture_abox()
    assert ontology.vocab_digest(extended) != ontology.vocab_digest(vocab)     # the TBox did change (needs a version bump)
    for fn in (to_triples, to_turtle, to_jsonld):
        assert fn(abox, vocab) == fn(abox, extended)
    assert not any("compliance" in fn(abox, extended) for fn in (to_triples, to_turtle, to_jsonld))


# --- TBox / ABox separation ---

def test_ontology_directory_holds_no_instances():
    names = sorted(p.name for p in Path(ontology.VOCAB_PATH).parent.iterdir())
    assert names == ["README.md", "VERSIONS.lock", "fmea.vocab.json"]


# --- review fixes: URI/value holes ---

@pytest.mark.parametrize("triple", [
    ("fmea:finding-abc\n", "label", "x"),
    (["fmea:finding-abc"], "label", "x"),
    ("fmea:finding-abc", ["label"], "x"),
    ("fmea:finding-abc", "label", "\ud800"),
])
def test_validator_rejects_malformed_terms(triple):
    with pytest.raises(OntologyError):
        validate([triple])


def test_entity_uri_rejects_trailing_newline():
    with pytest.raises(OntologyError):
        entity_uri("Finding", "abc\n")


# --- well-formedness: output parses as RDF and both formats give the same graph (rdflib, test-only) ---

def test_turtle_and_jsonld_parse_to_the_same_graph():
    import rdflib
    from rdflib.compare import isomorphic
    abox = fixture_abox()
    ttl, jld = rdflib.Graph(), rdflib.Graph()
    ttl.parse(data=to_turtle(abox), format="turtle")
    jld.parse(data=to_jsonld(abox), format="json-ld")
    assert len(ttl) == len(set(abox)) + len({s for s, _, _ in abox} | {o for _, p, o in abox if isinstance(o, str) and o.startswith("fmea:")})
    assert isomorphic(ttl, jld)
    ns = rdflib.Namespace("urn:fmea:")
    assert (ns["finding-" + FID], ns.severity, rdflib.Literal(9)) in ttl


def test_literal_escaping_round_trips_through_a_parser():
    import rdflib
    text = 'quote " backslash \\ tab \t newline \n unicode é \x01'
    g = rdflib.Graph().parse(data=to_turtle([("fmea:finding-a", "label", text)]), format="turtle")
    assert [str(o) for o in g.objects(rdflib.URIRef("urn:fmea:finding-a"), rdflib.URIRef("urn:fmea:label"))] == [text]


# --- B-079 (a): chain edges (ADR-037) ---

def chain_abox(with_evidence=True, with_confidence=True):
    f1, f2 = finding_uri(FID), finding_uri("f_fedcba9876543210")
    chain, edge, ev = entity_uri("Chain", "c1"), entity_uri("ChainEdge", "e1"), entity_uri("Evidence", "e1")
    triples = [(chain, "hasStep", f1), (chain, "hasStep", f2), (chain, "hasEdge", edge),
               (chain, "severity", 9), (chain, "occurrence", 4), (chain, "detectability", 7),
               (chain, "confidence", 0.6), (chain, "subsumes", f2), (chain, "cutPoint", f1),
               (f1, "effect", "trust-boundary"), (f2, "precondition", "trust-boundary"),
               (edge, "edgeFrom", f1), (edge, "edgeTo", f2), (ev, "quote", QUOTE)]
    if with_evidence:
        triples.append((edge, "hasEvidence", ev))
    if with_confidence:
        triples.append((edge, "confidence", 0.8))
    return triples


def test_validator_accepts_a_chain_with_edges_scores_subsumed_nodes_and_cut_points():
    validate(chain_abox())
    assert "fmea:chainedge-e1 fmea:edgeFrom" in to_triples(chain_abox())


@pytest.mark.parametrize("kwargs, missing", [({"with_evidence": False}, "hasEvidence"), ({"with_confidence": False}, "confidence")])
def test_validator_rejects_a_chain_edge_without_evidence_or_confidence(kwargs, missing):
    with pytest.raises(OntologyError, match=missing):
        validate(chain_abox(**kwargs))


def test_validator_rejects_an_edge_that_is_only_referenced():
    with pytest.raises(OntologyError, match="edgeFrom"):
        validate([("fmea:chain-c1", "hasEdge", "fmea:chainedge-e9")])


@pytest.mark.parametrize("triple", [
    ("fmea:chainedge-e1", "edgeFrom", "fmea:component-a"),
    ("fmea:finding-abc", "edgeTo", "fmea:finding-abd"),
    ("fmea:chain-c1", "subsumes", "fmea:component-a"),
    ("fmea:chain-c1", "cutPoint", "fmea:chain-c2"),
    ("fmea:chain-c1", "severity", 11),
    ("fmea:chain-c1", "hasEdge", "fmea:finding-abc"),
    ("fmea:finding-abc", "effect", "trust_boundary"),
])
def test_validator_rejects_malformed_chain_triples(triple):
    with pytest.raises(OntologyError):
        validate([triple])


def test_chain_turtle_is_byte_stable_regardless_of_input_order():
    a = chain_abox()
    assert to_turtle(a) == to_turtle(list(reversed(a)))
