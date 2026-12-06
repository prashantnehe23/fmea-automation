"""B-098 phase 2 (ADR-045): per-agent scores kept per scan, and the fixture eval runner."""
import json
import shutil
from pathlib import Path

import pytest

import core.llm as llm
import memory.db as db
import workflows.fmea_pipeline as pipeline
from agents.evaluator import evaluate_pipeline
from agents.llm_judge import JudgeVerdict
from benchmarks import eval_fixtures
from core import agent_eval, agent_scores, budget, checkpoints
from core.agent_eval import EvalRefused, Fixture
from memory import agent_score_store as store
from test_finding_lifecycle import Harness, failure

BASELINE = Path(eval_fixtures.__file__).with_name("eval_baseline.json")
SECRET = "sk-PLANTED-SECRET-0123456789"
from types import SimpleNamespace
WS_OBJ = SimpleNamespace(customer="Own", project="proj", function="", business_tier="Tier 1", user_type="b2b", business_context="", customer_learning=True)


@pytest.fixture
def h(monkeypatch, tmp_path):
    import core.settings as settings
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    harness = Harness(monkeypatch, tmp_path)
    monkeypatch.setattr(pipeline, "evaluate_pipeline", evaluate_pipeline)         # the real rule evaluator, not the harness's stand-in
    monkeypatch.delenv("FMEA_KEY_OWNER", raising=False)
    return harness


def rows(sql="SELECT * FROM agent_scores ORDER BY id", args=()):
    return store._read(sql, args)


# ── scores kept per scan ──────────────────────────────────────────────────────

def test_rule_scores_and_judge_verdicts_persist_per_scan_with_model_and_prompt_digest_and_compare_across_versions(h, monkeypatch):
    monkeypatch.setattr(pipeline, "run_llm_judge", lambda *a, **k: [JudgeVerdict("saboteur", 0.1, 0.1, 0.1, 0.1, "advisory words")])
    for model, digest in (("gpt-5.1", "digest-one"), ("gpt-5.1", "digest-one"), ("gpt-5.1", "digest-two")):
        monkeypatch.setattr(llm, "get_model_name", lambda m=model: m)
        monkeypatch.setattr(checkpoints, "prompt_version", lambda d=digest: d)
        h.scan([failure("A"), failure("B")], code=f"code {digest}")
    rule = rows("SELECT * FROM agent_scores WHERE source='rule' AND agent='saboteur'")
    assert len(rule) == 3 and {r["prompt_version"] for r in rule} == {"digest-one", "digest-two"} and all(r["model"] == "gpt-5.1" and r["run_id"] for r in rule)
    assert {r["agent"] for r in rows("SELECT * FROM agent_scores WHERE source='rule'")} >= {"surveyor", "saboteur", "actuary", "validator"}
    seen = store.versions("saboteur", "rule")
    assert [(v["prompt_version"], v["n"]) for v in seen] == [("digest-one", 2), ("digest-two", 1)] and all(0 <= v["mean"] <= 1 for v in seen)
    judge = rows("SELECT * FROM agent_scores WHERE source='judge'")
    assert len(judge) == 3 and judge[0]["score"] == 0.1 and json.loads(judge[0]["detail"]) == {"reasoning_quality": 0.1, "specificity": 0.1, "calibration": 0.1}
    assert 0.1 not in store.gate_scores("saboteur")                                      # the judge never enters what a decision rests on
    assert store.gate_scores("saboteur") == [r["score"] for r in rule]


def test_scores_hold_only_numbers_no_source_prompt_model_text_or_key(h, monkeypatch):
    monkeypatch.setattr(pipeline, "run_llm_judge", lambda *a, **k: [JudgeVerdict("saboteur", 0.5, 0.5, 0.5, 0.5, f"the key is {SECRET}")])
    h.scan([failure(f"Leaks {SECRET}", f"a.py:1 `key = '{SECRET}'`")], code=f"key = '{SECRET}'")
    assert rows()
    for r in rows():
        assert isinstance(r["score"], float) and all(isinstance(v, (int, float, bool)) for v in json.loads(r["detail"]).values())
    assert SECRET not in json.dumps(rows()) and "advisory" not in json.dumps(rows())
    for bad in ({"note": "free text"}, {"Bad Key": 1}, {"commentary": SECRET}, {"x": None}):
        with pytest.raises(agent_scores.ScoreRejected):
            agent_scores.clean_detail(bad)
    with pytest.raises(agent_scores.ScoreRejected):
        agent_scores.row("saboteur", "not_a_source", 1.0, {})
    agent_eval.run(eval_fixtures.default_fixtures())
    dump = json.dumps([rows("SELECT * FROM eval_runs"), rows()])
    recorded = json.loads(eval_fixtures.DEFAULT_RECORDING.read_text())["repos"]["shop-api"]["runs"][0]["findings"][0]
    assert recorded["failure_mode"] not in dump and recorded["evidence"] not in dump and "cosign sign-blob" not in dump       # no finding text, no code


# ── the fixture eval runner ───────────────────────────────────────────────────

def test_replay_gives_identical_per_agent_scores_twice_and_changes_when_a_recording_changes(h, tmp_path):
    first = agent_eval.run(eval_fixtures.default_fixtures())
    second = agent_eval.run(eval_fixtures.default_fixtures())
    assert [r["scores"] for r in first["runs"]] == [r["scores"] for r in second["runs"]] and first["gate"] == second["gate"]
    data = json.loads(eval_fixtures.DEFAULT_RECORDING.read_text())
    for repo in data["repos"].values():
        for run in repo["runs"]:
            run["findings"] = run["findings"][: max(1, len(run["findings"]) // 2)]       # a recording of a worse run
    worse = tmp_path / "worse.json"
    worse.write_text(json.dumps(data))
    third = agent_eval.run(eval_fixtures.default_fixtures(recording=worse))
    assert third["gate"]["saboteur"] != first["gate"]["saboteur"]
    assert [r["scores"] for r in third["runs"] if r["fixture"].startswith("chain:")] == [r["scores"] for r in first["runs"] if r["fixture"].startswith("chain:")]


def test_the_eval_suite_passes_with_the_synthetic_fixtures_included_and_matches_the_stored_baseline(h):
    out = agent_eval.run(eval_fixtures.default_fixtures())
    names = [r["fixture"] for r in out["runs"]]
    assert {"chain:ci_release", "chain:web_admin", "chain:data_export"} <= set(names) and len([n for n in names if n.startswith("seeded:")]) == 6
    assert all(r["status"] == "ok" for r in out["runs"])
    for r in out["runs"]:
        if r["fixture"].startswith("chain:"):                                              # the chain fixtures reproduce their labels exactly
            assert r["scores"]["linker"] == {"chain_recall": 1.0, "chain_precision": 1.0, "planted_edge_rejected": 1.0,
                                             "evidence_validity": 1.0, "chain_score_exact": 1.0}
    baseline = json.loads(BASELINE.read_text())
    assert {r["fixture"]: r["scores"] for r in out["runs"]} == baseline                    # no per-agent regression against the stored numbers


def test_a_prompt_or_model_change_shows_a_per_agent_delta_between_two_recordings(h, tmp_path):
    before = agent_eval.run(eval_fixtures.default_fixtures())
    other = sorted(eval_fixtures.RESULTS_DIR.glob("baseline-mistral-large-4-low-*.json"))[0]
    after = agent_eval.run(eval_fixtures.default_fixtures(recording=other))
    pick = lambda out: next(r["eval_run"] for r in out["runs"] if r["fixture"] == "seeded:shop-api")      # noqa: E731
    delta = agent_eval.compare(pick(before), pick(after))
    assert delta["before"]["model"] != delta["after"]["model"] and set(delta["delta"]) == {"saboteur", "actuary"}
    assert any(v != 0 for v in delta["delta"]["saboteur"]["metrics"].values())
    chain_before = next(r["eval_run"] for r in before["runs"] if r["fixture"] == "chain:ci_release")
    chain_after = next(r["eval_run"] for r in after["runs"] if r["fixture"] == "chain:ci_release")
    assert set(agent_eval.compare(chain_before, chain_after)["delta"]["linker"]["metrics"].values()) == {0.0}
    with pytest.raises(EvalRefused):
        agent_eval.compare(pick(before), chain_before)


def live_fixture(name, cost_usd):
    def live():
        from core.costs import compute_cost
        budget.record("gpt-5.1", int(cost_usd / compute_cost("gpt-5.1", 1_000_000, 0) * 1_000_000), 0)       # what a real scan's calls would add up to
        return {"saboteur": {"recall": 0.5}}
    return Fixture(name=name, split="dev", kind="seeded", model="m", recording="r", replay=lambda: {}, live=live)


def test_a_live_run_refuses_to_start_without_a_ceiling_and_stops_at_it(h):
    fixtures = [live_fixture("a", 0.5), live_fixture("b", 0.5), live_fixture("c", 0.5)]
    for kw in ({}, {"max_usd": 0}):
        with pytest.raises(EvalRefused, match="ceiling"):
            agent_eval.run(fixtures, mode="live", live_model="gpt-5.1", **kw)
    with pytest.raises(EvalRefused, match="model"):
        agent_eval.run(fixtures, mode="live", max_usd=1.0)
    assert rows("SELECT * FROM eval_runs") == []                                           # nothing started
    out = agent_eval.run(fixtures, mode="live", max_usd=0.8, live_model="gpt-5.1")
    assert [(r["fixture"], r["status"]) for r in out["runs"]] == [("a", "ok"), ("b", "stopped_at_ceiling"), ("c", "not_run")]
    assert out["ceiling_usd"] == 0.8 and out["runs"][0]["cost_usd"] == pytest.approx(0.5)
    assert [r["status"] for r in rows("SELECT * FROM eval_runs ORDER BY id")] == ["ok", "stopped_at_ceiling"]


def test_a_live_run_never_goes_above_the_platforms_hard_limit(h, monkeypatch):
    monkeypatch.setenv("FMEA_KEY_OWNER", "platform")
    out = agent_eval.run([live_fixture("a", 0.1)], mode="live", max_usd=50.0, live_model="gpt-5.1")
    assert out["ceiling_usd"] == 2.0 and out["runs"][0]["status"] == "ok"


def test_the_split_is_enforced_from_ten_fixtures_and_the_gate_then_uses_the_held_out_ones(h):
    def fixture(i, split, value):
        return Fixture(name=f"f{i}", split=split, kind="synthetic", model="canned", recording="r", replay=lambda v=value: {"linker": {"x": v}})
    nine = [fixture(i, "dev", 0.2) for i in range(9)]
    assert agent_eval.run(nine)["split_enforced"] is False and agent_eval.run(nine)["gate"] == {"linker": 0.2}
    ten = [fixture(i, "dev", 0.2) for i in range(7)] + [fixture(i, "held_out", 0.9) for i in range(7, 10)]
    out = agent_eval.run(ten)
    assert out["split_enforced"] is True and out["gate"] == {"linker": 0.9}                 # decided on the held-out ones only
    with pytest.raises(EvalRefused, match="tagged"):
        agent_eval.run(ten[:-1] + [fixture(10, "", 0.5)])


# ── retention and deletion of the per-scan scores, and a refused score ────────

def test_a_scans_scores_follow_the_trace_retention_and_the_projects_deletion_but_fixture_rows_stay(h):
    from memory import trace_store
    old = "2000-01-01T00:00:00"
    mine = db.upsert_workspace(WS_OBJ)
    rows_ = [dict(agent="saboteur", source="rule", score=0.5, workspace_id=mine), dict(agent="saboteur", source="judge", score=0.4, workspace_id=mine)]
    store.add_scores(rows_)
    store.add_scores([dict(agent="linker", source="fixture", score=1.0, eval_run_id=7)])
    trace_store._write("UPDATE agent_scores SET created_at=? WHERE source='judge'", (old,))
    trace_store.purge(180)
    assert [r["source"] for r in rows()] == ["rule", "fixture"]                              # the old per-scan score is purged, the fixture row is not
    trace_store.delete_for_workspace(mine)
    assert [r["source"] for r in rows()] == ["fixture"]


def test_a_refused_score_does_not_cost_the_scan_its_others_and_the_trace_says_so(h, monkeypatch):
    monkeypatch.setattr(pipeline, "run_llm_judge", lambda *a, **k: [JudgeVerdict("Bad Agent Name", 0.5, 0.5, 0.5, 0.5, "x"), JudgeVerdict("saboteur", 0.6, 0.6, 0.6, 0.6, "y")])
    h.scan([failure("A")])
    assert [r["agent"] for r in rows("SELECT * FROM agent_scores WHERE source='judge'")] == ["saboteur"]
    assert rows("SELECT * FROM agent_scores WHERE source='rule'")
    from memory import trace_store
    warned = [e for e in trace_store._read("SELECT * FROM trace_events WHERE kind='warning'") if e["reason"] == "score_rejected"]
    assert len(warned) == 1 and warned[0]["n"] == 1 and warned[0]["stage"] == "eval"
