"""B-079 (d): what is done with the chains: Turtle export, ranking of fixes by chain weight, before/after in the in-memory rescan.

  AC1  the Turtle export of chains is byte-stable across identical rescans, and is served by a route that is in the policy tables
  AC2  the remediator applies fixes in chain order (greedy marginal since phase e); with no chains the order is unchanged
  AC3  each fix reports the chain weight of its finding before and after the in-memory rescan
(The diagram is tested in frontend/src/__tests__/ChainDiagram.test.jsx.)
"""
import json

import pytest

import agents.remediator as remediator
from core import chain_linker, ontology
from core.models import FailureMode, RemediationPlan, RemediationResult, RiskScore
from test_auth import CSRF, _client, _user, admin, app  # noqa: F401  (fixtures)
from test_b079c2_linker_stage import CODE, h, two  # noqa: F401  (the scripted-model scan harness)


# ── Turtle ───────────────────────────────────────────────────────────────────

def test_the_turtle_export_is_byte_stable_across_identical_rescans(h):
    a, b = h.scan(two(), code=CODE), h.scan(two(), code=CODE)
    ttl = chain_linker.chains_turtle(a["chains"])
    assert ttl == chain_linker.chains_turtle(b["chains"]) and "fmea:Chain" in ttl and "fmea:ChainEdge" in ttl
    assert ttl.encode() == chain_linker.chains_turtle(json.loads(json.dumps(b["chains"]))).encode()      # after the snapshot's JSON round trip


def test_the_turtle_export_does_not_depend_on_triple_order_and_parses_to_the_same_graph(h):
    chains = h.scan(two(), code=CODE)["chains"]
    shuffled = dict(chains, triples=list(reversed(chains["triples"])))
    assert chain_linker.chains_turtle(shuffled) == chain_linker.chains_turtle(chains)
    import rdflib
    graph = rdflib.Graph().parse(data=chain_linker.chains_turtle(chains), format="turtle")
    assert len(graph) >= len(chains["triples"]) and any("chain-" in str(s) for s in graph.subjects())


def test_a_scan_without_chains_exports_an_empty_document():
    assert chain_linker.chains_turtle(None) == chain_linker.chains_turtle({"triples": []}) == "@prefix fmea: <urn:fmea:> .\n"


def make_job(chains):
    from memory import scan_jobs as jobs
    job = jobs.create("scan", None, 1)
    jobs.mark_started(job)
    jobs.finish(job, "completed", result={"failures": [], "risks": [], **({"chains": chains} if chains is not None else {})}, source="x\n")
    return job


def test_the_chains_route_serves_turtle_to_a_reader_and_hides_it_from_others(app, admin, h, monkeypatch):    # noqa: F811
    chains = h.scan(two(), code=CODE)["chains"]
    job = make_job(chains)
    r = admin.get(f"/api/scans/{job}/chains.ttl")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/turtle") and r.text == chain_linker.chains_turtle(chains)
    assert admin.get(f"/api/scans/{make_job(None)}/chains.ttl").status_code == 404
    assert admin.get("/api/scans/9999/chains.ttl").status_code == 404
    stranger = _user(admin, "stranger", "viewer")
    assert stranger.get(f"/api/scans/{job}/chains.ttl").status_code == 404


def test_the_chains_route_is_in_both_policy_tables():
    from api.policy import POLICY, PROJECT_SCOPE
    key = ("GET", "/api/scans/{scan_id}/chains.ttl")
    assert POLICY[key] == "read" and PROJECT_SCOPE[key] == "scan_id"


# ── remediator: order by chain weight ────────────────────────────────────────

def fid(n):
    return f"f_{n:016x}"


def scenario(n, name, rpn):
    f = FailureMode(failure_mode=name, attack_chain=["s"], business_impact="i", blast_radius="b", trigger="t", evidence="a.py:1 `x`").model_copy(
        update={"finding_id": fid(n)})                       # the model's validator drops the id on construction; the pipeline sets it this way
    p = RemediationPlan(finding_id=fid(n), failure_mode=name, fixes=["fix"])
    r = RiskScore(finding_id=fid(n), failure_mode=name, severity=5, occurrence=5, detection=5, rpn=rpn, priority="High", justification="j",
                  severity_rationale="", occurrence_rationale="", detection_rationale="")
    return f, p, r


def chain(*ids, rpn):
    return {"id": "c" + "".join(str(i) for i in ids), "findings": [fid(i) for i in ids], "rpn": rpn}


def test_chain_weight_is_the_sum_of_the_rpn_of_the_chains_through_a_finding():
    assert chain_linker.chain_weights({"chains": [chain(1, 2, rpn=100), chain(2, 3, rpn=50)]}) == {fid(1): 100, fid(2): 150, fid(3): 50}
    assert chain_linker.chain_weights(None) == {} and chain_linker.chain_weights({"chains": []}) == {}


@pytest.fixture
def fixes(monkeypatch):
    order = []

    def generate_fix(failure, plan, code):
        order.append(failure.failure_mode)
        return RemediationResult(failure_mode=failure.failure_mode, before_rpn=0, patched_snippet="")
    monkeypatch.setattr(remediator, "generate_fix", generate_fix)
    return order


def rescan(monkeypatch, risks, chains=None):
    import workflows.fmea_pipeline as pipeline
    monkeypatch.setattr(pipeline, "run_fmea", lambda *a, **k: {"risks": risks, "failures": [], "chains": chains})


def test_a_finding_that_breaks_a_chain_goes_before_a_standalone_finding_it_outvalues(fixes, monkeypatch):
    """(The ordering rule of phase d, chain weight first, was replaced by the greedy marginal order in phase e; see test_b079e_fix_order.py.)"""
    rows = [scenario(1, "Alone", 150), scenario(2, "OnChainLow", 100), scenario(3, "OnChainHigh", 120)]
    rescan(monkeypatch, [r for _, _, r in rows])
    remediator.apply_and_rescan([f for f, _, _ in rows], [p for _, p, _ in rows], [r for _, _, r in rows], "code", chains={"chains": [chain(2, 3, rpn=200)]})
    assert fixes == ["OnChainHigh", "Alone", "OnChainLow"]


def test_without_chains_the_order_is_by_rpn_as_before(fixes, monkeypatch):
    rows = [scenario(1, "Alone", 300), scenario(2, "OnChainLow", 100), scenario(3, "OnChainHigh", 120)]
    rescan(monkeypatch, [r for _, _, r in rows])
    remediator.apply_and_rescan([f for f, _, _ in rows], [p for _, p, _ in rows], [r for _, _, r in rows], "code")
    assert fixes == ["Alone", "OnChainHigh", "OnChainLow"]


def test_each_fix_reports_the_chain_weight_before_and_after_the_in_memory_rescan(fixes, monkeypatch):
    rows = [scenario(1, "Entry", 120), scenario(2, "Impact", 100), scenario(3, "Alone", 90)]
    after_rows = [scenario(1, "Entry", 60)[2], scenario(2, "Impact", 100)[2], scenario(3, "Alone", 90)[2]]
    new_failures = [f for f, _, _ in rows]                                    # same finding ids and names after the rescan
    import workflows.fmea_pipeline as pipeline
    monkeypatch.setattr(pipeline, "run_fmea", lambda *a, **k: {"risks": after_rows, "failures": new_failures, "chains": {"chains": []}})   # the chain is gone
    out = remediator.apply_and_rescan(new_failures, [p for _, p, _ in rows], [r for _, _, r in rows], "code", chains={"chains": [chain(1, 2, rpn=250)]})
    by = {r.failure_mode: (r.chain_weight, r.chain_weight_after) for r in out}
    assert by == {"Entry": (250, 0), "Impact": (250, 0), "Alone": (0, 0)}


def test_a_rescan_that_still_has_the_chain_reports_its_new_weight(fixes, monkeypatch):
    rows = [scenario(1, "Entry", 120), scenario(2, "Impact", 100)]
    import workflows.fmea_pipeline as pipeline
    failures = [f for f, _, _ in rows]
    monkeypatch.setattr(pipeline, "run_fmea", lambda *a, **k: {"risks": [r for _, _, r in rows], "failures": failures, "chains": {"chains": [chain(1, 2, rpn=90)]}})
    out = remediator.apply_and_rescan(failures, [p for _, p, _ in rows], [r for _, _, r in rows], "code", chains={"chains": [chain(1, 2, rpn=250)]})
    assert [(r.chain_weight, r.chain_weight_after) for r in out] == [(250, 90), (250, 90)]


def test_the_remediation_route_gives_the_findings_their_ids_back_so_chain_weights_match(app, admin, monkeypatch):    # noqa: F811
    """FailureMode(**stored) drops finding_id (its input coercion); the route restores it from the stored scan."""
    from memory import scan_jobs as jobs
    seen = {}
    monkeypatch.setattr("api.routers.remediation.apply_and_rescan", lambda failures, plans, risks, code, ws, chains=None: seen.update(
        ids=[f.finding_id for f in failures], chains=chains) or [])
    f, p, r = scenario(1, "Entry", 100)
    job = jobs.create("scan", None, 1)
    jobs.mark_started(job)
    jobs.finish(job, "completed", source="x = 1\n", result={"failures": [f.model_dump()], "risks": [r.model_dump()], "remediations": [p.model_dump()],
                                                          "chains": {"chains": [chain(1, 2, rpn=50)]}})
    admin.post("/api/remediate", json={"scan_id": job})
    assert seen["ids"] == [fid(1)] and seen["chains"] == {"chains": [chain(1, 2, rpn=50)]}
