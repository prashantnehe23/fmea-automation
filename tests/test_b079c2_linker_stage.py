"""B-079 (c2): the "linker" stage in the scan pipeline (ADR-037; stage name per the anchor, result keys "chains" and "chains_stats").

  AC1  the stage runs between the judge and the registry and puts result["chains"] and result["chains_stats"] on the scan
  AC2  a spend stop or a cancel inside the stage is a partial result or a cancelled job; stages_not_run starts at "linker"
  AC3  an ordinary failure of the model call degrades to status "failed"; the scan completes
  AC4  the model call is a checkpoint unit (B-071): a resumed scan does not repeat it
  AC5  the cost estimate counts the extra call per 60 findings
  AC6  the result serialises and the front end names the stage
"""
import json
import re

import pytest

import workflows.fmea_pipeline as pipeline
from core import budget, chain_linker, job_context, ontology
from core.github_fetcher import file_block
from core.partial_result import STAGES
from test_finding_lifecycle import Harness, failure

CODE = file_block("app.py", "token = os.environ['CI_TOKEN']\nrun_untrusted_step(token)\nupload(dist, token)\nsign(dist)\n")
EFFECT, PRECONDITION = "run_untrusted_step(token)", "upload(dist, token)"


def tags_answer(prompt, max_tokens=0):
    """The model, scripted: the first finding in the prompt has an effect, the second the matching precondition."""
    ids = list(dict.fromkeys(re.findall(r"f_[0-9a-f]{16}", prompt)))
    tag = lambda term, quote: {"term": term, "file": "app.py", "quote": quote, "confidence": 0.8}      # noqa: E731
    return json.dumps({"findings": [
        {"id": ids[0], "preconditions": [], "effects": [tag("code-exec-with-token", EFFECT)]},
        {"id": ids[1], "preconditions": [tag("code-exec-with-token", PRECONDITION)], "effects": []}]})


@pytest.fixture
def h(monkeypatch, tmp_path):
    harness = Harness(monkeypatch, tmp_path)
    harness.calls = []
    monkeypatch.setattr(pipeline, "call_llm", lambda prompt, max_tokens=0: harness.calls.append(prompt) or tags_answer(prompt))
    return harness


def two():
    return [failure("First finding"), failure("Second finding")]


def test_the_stage_sits_between_the_judge_and_the_registry():
    assert STAGES.index("llm_judge") + 1 == STAGES.index("linker") == STAGES.index("registry") - 1


def test_the_scan_result_carries_chains_and_their_counters(h):
    seen = []
    result = h.scan(two(), code=CODE, on_progress=seen.append)
    assert seen.index("linker") > seen.index("validator") and seen.index("linker") < seen.index("registry")
    chains = result["chains"]
    assert chains["status"] == "ok" and len(chains["chains"]) == 1 and len(chains["edges"]) == 1
    ontology.validate([tuple(t) for t in chains["triples"]])
    assert result["chains_stats"] == {"considered": 2, "matched": 1, "rejected_by_verifier": 0, "rejected_by_caps": 0, "rejected_output": 0}
    assert len(h.calls) == 1 and chains["chains"][0]["findings"] == [f.finding_id for f in result["failures"]]


def test_the_chain_uses_the_scored_severity_occurrence_and_detection(h):
    result = h.scan(two(), code=CODE)
    risks = result["risks"]
    chain = result["chains"]["chains"][0]
    assert (chain["severity"], chain["detectability"]) == (max(r.severity for r in risks), max(r.detection for r in risks))
    assert chain["occurrence"] == max(1, int(10 * (risks[0].occurrence / 10) * (risks[1].occurrence / 10) + 0.5))


def test_fewer_than_two_findings_make_no_model_call_and_no_chains(h):
    result = h.scan([failure("Only one")], code=CODE)
    assert h.calls == [] and result["chains"]["status"] == "none" and result["chains"]["chains"] == []
    assert result["chains_stats"]["considered"] == 0


def test_the_prompt_carries_the_findings_as_data_and_the_scan_still_has_its_other_results(h):
    result = h.scan(two(), code=CODE)
    assert "<untrusted_data" in h.calls[0] and result["risks"] and result["remediations"] is not None


# ── spend ceiling and cancel (AC2) ────────────────────────────────────────────

def test_a_spend_stop_when_the_stage_starts_is_a_partial_result_that_starts_at_the_linker(h):
    def stop(name):
        if name == "linker":
            raise budget.BudgetReached("limit")
    result = h.scan(two(), code=CODE, on_progress=stop)
    assert result["budget_reached"] and result["stages_not_run"] == STAGES[STAGES.index("linker"):] == ["linker", "registry", "eval"]
    assert "chains" not in result and h.calls == []


def test_a_spend_stop_inside_the_model_call_is_the_same_partial_result(h, monkeypatch):
    monkeypatch.setattr(pipeline, "call_llm", lambda *a, **k: (_ for _ in ()).throw(budget.BudgetReached("limit")))
    result = h.scan(two(), code=CODE)
    assert result["budget_reached"] and result["stages_not_run"] == ["linker", "registry", "eval"] and "chains" not in result
    assert [r.severity for r in result["risks"]] and result["judge_verdicts"] is not None


def test_a_stop_after_the_stage_keeps_the_chains(h):
    def stop(name):
        if name == "registry":
            raise budget.BudgetReached("limit")
    result = h.scan(two(), code=CODE, on_progress=stop)
    assert result["stages_not_run"] == ["registry", "eval"] and result["chains"]["status"] == "ok" and result["chains_stats"]["matched"] == 1


def test_a_cancel_inside_the_model_call_cancels_the_scan(h, monkeypatch):
    monkeypatch.setattr(pipeline, "call_llm", lambda *a, **k: (_ for _ in ()).throw(job_context.ScanCancelled()))
    with pytest.raises(job_context.ScanCancelled):
        h.scan(two(), code=CODE)


# ── degrade (AC3) ─────────────────────────────────────────────────────────────

def test_an_ordinary_failure_of_the_call_degrades_and_the_scan_completes(h, monkeypatch):
    monkeypatch.setattr(pipeline, "call_llm", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("provider said no")))
    result = h.scan(two(), code=CODE)
    assert result["chains"]["status"] == "failed" and result["chains"]["chains"] == [] and "provider said no" not in json.dumps(result["chains"])
    assert result.get("budget_reached") is None and result["risks"] and result["db_scan_id"]


def test_an_invalid_answer_twice_is_a_partial_chains_result_not_a_failed_scan(h, monkeypatch):
    monkeypatch.setattr(pipeline, "call_llm", lambda *a, **k: "not json")
    result = h.scan(two(), code=CODE)
    assert result["chains"]["status"] == "partial" and result["chains_stats"]["rejected_output"] == 1 and result["chains"]["triples"] == []


# ── estimate, serialisation, front end (AC5, AC6) ─────────────────────────────

def test_the_estimate_counts_one_linker_call_per_sixty_findings():
    from core import estimate
    assert estimate.linker_calls(0) == 0 and estimate.linker_calls(1) == 1 and estimate.linker_calls(60) == 1 and estimate.linker_calls(61) == 2
    a = estimate._tokens([1000], 10)
    assert a[0] == estimate.CALLS_PER_BATCH + estimate.SHARED_CALLS + 10 * estimate.REMEDIATION_CALLS_PER_FINDING + 1


def test_the_result_serialises_with_its_chains(h):
    from api.schemas import serialize_result
    result = h.scan(two(), code=CODE)
    out = json.loads(json.dumps(serialize_result(result), default=str))
    assert out["chains"]["status"] == "ok" and out["chains_stats"]["matched"] == 1


# ── checkpoint (AC4) ──────────────────────────────────────────────────────────

from tests.test_b071_checkpoints import job, rig  # noqa: E402,F401  (the B-071 scan-job rig and its fixture)


def test_a_resumed_scan_does_not_repeat_the_linker_call(rig, monkeypatch):
    from memory import db
    calls = []
    monkeypatch.setattr(pipeline, "call_llm", lambda prompt, max_tokens=0: calls.append(1) or tags_answer(prompt))
    real, state = pipeline.register_new_scenarios, {"broke": False}

    def broken_once(*a, **k):
        if not state["broke"]:
            state["broke"] = True
            raise RuntimeError("the registry write failed")
        return real(*a, **k)
    monkeypatch.setattr(pipeline, "register_new_scenarios", broken_once)
    first = rig.start(code=CODE)
    assert job(first)["state"] == "failed" and len(calls) == 1
    assert [r[0] for r in db.get_db().execute("SELECT key FROM scan_checkpoints WHERE job_id=? AND stage='linker'", (first,))][0].startswith("chunk:")
    rig.resume(first, code=CODE)
    assert job(first)["state"] == "completed" and len(calls) == 1                     # the stored tags were used
