"""B-098 phase 1 (ADR-045) with B-072: the agent decision trace and the in-run checks."""
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import core.llm as llm
import memory.db as db
import workflows.fmea_pipeline as pipeline
from core import budget, scan_jobs, telemetry, trace
from core.models import SystemContext, ValidationResult
from memory import trace_store as store
from test_finding_lifecycle import WS, Harness, failure
from tests.test_b071_checkpoints import CODES, PER_BATCH, job, rig, wait_done  # noqa: F401  (fixtures)
from tests.test_b073_record_replay import FakeClient

CSRF = {"X-Requested-With": "fmea"}
STAGES_RUN = ["surveyor", "saboteur", "controls", "root_cause", "crypto", "actuary", "sre", "validator", "llm_judge", "linker"]
SECRET = "sk-PLANTED-SECRET-0123456789"


@pytest.fixture
def h(monkeypatch, tmp_path):
    import core.settings as settings
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    return Harness(monkeypatch, tmp_path)


def spans():
    return store._read("SELECT * FROM trace_spans ORDER BY id")


def events(kind=None):
    rows = store._read("SELECT * FROM trace_events" + (" WHERE kind=?" if kind else "") + " ORDER BY id", (kind,) if kind else ())
    for r in rows:
        r["detail"] = json.loads(r["detail"]) if r["detail"] else {}
    return rows


def use_model(monkeypatch, client):
    monkeypatch.setattr(llm, "_get_client", lambda pid: client)
    monkeypatch.setattr(llm, "get_model_name", lambda: "gpt-5.1")


# ── spans ─────────────────────────────────────────────────────────────────────

def test_every_stage_of_a_scan_writes_one_span_with_model_digest_time_tokens_cost_and_counts(h, monkeypatch):
    use_model(monkeypatch, FakeClient())
    monkeypatch.setattr(pipeline, "run_surveyor", lambda code, business_context="": (llm.call_llm("survey the system"),
                        SystemContext(tiering={}, attack_surfaces=[], failure_domains=[]))[1])
    h.scan([failure("A"), failure("B")])
    rows = spans()
    assert [r["stage"] for r in rows] == STAGES_RUN                                       # one per stage, in order
    from core.checkpoints import prompt_version
    for r in rows:
        assert r["model"] == "gpt-5.1" and r["provider"] and r["prompt_version"] == prompt_version() and r["duration_ms"] >= 0
        assert r["status"] == "ok" and r["repairs"] == 0 and r["truncated"] == 0 and r["run_id"] == rows[0]["run_id"]
    survey = next(r for r in rows if r["stage"] == "surveyor")
    assert survey["prompt_tokens"] > 0 and survey["completion_tokens"] > 0 and survey["cost_usd"] > 0
    by = {r["stage"]: r for r in rows}
    assert (by["saboteur"]["items_in"], by["saboteur"]["items_out"]) == (1, 2) and by["actuary"]["items_out"] == 2 and by["validator"]["items_out"] == 2


def test_a_reply_that_needs_repair_and_one_that_is_cut_short_each_record_a_warning_on_their_stage(h, monkeypatch):
    class Cut(FakeClient):
        def _create(self, **kw):
            r = super()._create(**kw)
            r.choices[0].finish_reason = "length"
            return r
    use_model(monkeypatch, Cut())
    def repaired_saboteur(code, context, **kw):
        llm.extract_json_text('[{"a": 1,}]')                                              # a trailing comma: invalid JSON as sent
        return list(h.next_failures)
    def cut_surveyor(code, business_context=""):
        llm.call_llm("survey the system")                                                 # the model stops at its token limit, every time
        return SystemContext(tiering={}, attack_surfaces=[], failure_domains=[])
    monkeypatch.setattr(pipeline, "run_saboteur", repaired_saboteur)
    monkeypatch.setattr(pipeline, "run_surveyor", cut_surveyor)
    result = h.scan([failure("A")])
    assert result["failures"]                                                              # warnings never fail a scan
    warned = {(e["stage"], e["reason"]) for e in events("warning")}
    assert ("saboteur", "repaired_output") in warned and ("surveyor", "truncated_reply") in warned
    assert next(r for r in spans() if r["stage"] == "saboteur")["repairs"] == 1 and next(r for r in spans() if r["stage"] == "surveyor")["truncated"] >= 1


def test_a_finding_citing_a_line_beyond_the_end_of_its_file_records_a_warning(h):
    code = "# ── a.py ──\nline one\nline two"                                              # two lines
    h.next_failures = [failure("Beyond", "a.py:50 `x = 1`"), failure("Inside", "a.py:2 `line two`")]
    pipeline.run_fmea(code, workspace=WS, force_rerun=True)
    outside = events("warning")
    assert [(e["reason"], e["detail"]["line"], e["detail"]["lines"]) for e in outside if e["reason"] == "citation_outside_file"] == [("citation_outside_file", 50, 2)]
    flagged = next(e for e in outside if e["reason"] == "citation_outside_file")["finding_id"]
    names = {r["finding_id"]: r["failure_mode"] for r in store._read("SELECT finding_id, failure_mode FROM scenarios")}
    assert names[flagged] == "Beyond"


def seed_baseline(stage, model, n=3, duration=0.001, tokens=1, items=10, workspace_id=None):
    for _ in range(n):
        store.add_span(run_id="old", workspace_id=workspace_id, attempt=1, stage=stage, started_at="2026-01-01T00:00:00", duration_ms=duration, status="ok",
                       model=model, provider="p", prompt_version="v", prompt_tokens=tokens, completion_tokens=0, cost_usd=0, items_in=1,
                       items_out=items, repairs=0, truncated=0, from_checkpoint=0)


def test_a_stage_far_above_its_baseline_in_time_or_tokens_records_a_warning(h, monkeypatch):
    use_model(monkeypatch, FakeClient())
    seed_baseline("surveyor", "gpt-5.1")
    monkeypatch.setattr(pipeline, "run_surveyor", lambda code, business_context="": (llm.call_llm("survey the system"),
                        SystemContext(tiering={}, attack_surfaces=[], failure_domains=[]))[1])
    h.scan([failure("A")])
    reasons = {e["reason"] for e in events("warning") if e["stage"] == "surveyor"}
    assert {"slower_than_baseline", "more_tokens_than_baseline"} <= reasons
    assert all(e["detail"]["factor"] == 3.0 for e in events("warning") if e["stage"] == "surveyor" and "baseline" in e["reason"])


def test_a_finding_count_far_from_the_projects_history_records_a_warning(h):
    workspace_id = db.upsert_workspace(WS)
    seed_baseline("saboteur", "gpt-5.1", items=12, workspace_id=workspace_id)
    h.scan([failure("Only one")])
    warned = [e for e in events("warning") if e["reason"] == "count_far_from_history"]
    assert len(warned) == 1 and warned[0]["stage"] == "saboteur" and warned[0]["n"] == 1 and warned[0]["detail"]["baseline"] == 12


def test_a_job_shows_its_warnings_on_the_job_and_in_the_progress_stream_and_still_completes(rig, monkeypatch):
    def repaired_saboteur(code, context, **kw):
        llm.extract_json_text('[{"a": 1,}]')
        return list(PER_BATCH[0])
    monkeypatch.setattr(pipeline, "run_saboteur", repaired_saboteur)
    first = rig.start()
    view = scan_jobs.view(first)
    assert view["state"] == "completed" and {"stage": "saboteur", "reason": "repaired_output", "n": 3} in view["warnings"]
    streamed = [p for _, p in scan_jobs._brokers[first].since(0) if p.get("stage") == "stage_warning"]
    assert {"stage": "stage_warning", "in_stage": "saboteur", "reason": "repaired_output", "n": 3} in streamed


# ── decisions ─────────────────────────────────────────────────────────────────

def test_items_dropped_by_merge_cap_and_rejection_are_listed_with_the_reason(h, monkeypatch):
    from tests.test_discovery_phase0 import BatchHarness
    h2 = BatchHarness(monkeypatch, __import__("pathlib").Path(db._DB_PATH).parent)
    h2.per_batch, h2.codes = [[failure("F1"), failure("Shared")], [failure("shared"), failure("F2"), failure("F3")]], [pipeline.number_lines(c) for c in CODES[:2]]
    monkeypatch.setattr(pipeline, "_link_findings", lambda failures, risks, code: ({"status": "ok", "tags": {}, "edges": [], "chains": [], "triples": []},
                        {"considered": 5, "matched": 1, "rejected_by_verifier": 2, "rejected_by_caps": 1, "rejected_output": 1, "rejected_by_nothing": 0}))
    pipeline.run_fmea("\n\n".join(CODES[:2]), workspace=WS, force_rerun=True, batches=CODES[:2], max_failure_modes=2)
    dropped = {(e["reason"], e["n"]) for e in events("item_dropped")}
    assert ("duplicate_of_other_batch", 1) in dropped and ("over_cap", 2) in dropped
    rejected = {(e["reason"], e["n"], e["stage"]) for e in events("rejected")}
    assert rejected == {("unevidenced_edge", 2, "linker"), ("over_cap", 1, "linker"), ("failed_schema", 1, "linker")}


def test_a_findings_chain_shows_the_actuary_score_the_validator_change_and_a_later_human_adjustment_in_order(h, monkeypatch):
    monkeypatch.setattr(pipeline, "run_validator", lambda fs, rs: [ValidationResult(failure_mode=f.failure_mode, severity_adjustment=1) for f in fs])
    result = h.scan([failure("Scored")])
    finding_id, workspace_id = result["failures"][0].finding_id, result["workspace_id"]
    db.save_adjustment(workspace_id, "Scored", 4, 4, 4, "a person judged it lower", finding_id=finding_id)
    chain = store.chain(workspace_id, finding_id)
    assert [c["kind"] for c in chain] == ["item_created", "score_set", "score_adjusted", "human_adjustment"]
    created, scored, adjusted, human = chain
    assert (scored["detail"]["severity"], scored["detail"]["rpn"]) == (8, 200)                    # the actuary's own score, before the validator
    assert (adjusted["detail"]["from_severity"], adjusted["detail"]["severity"], adjusted["detail"]["delta_rpn"]) == (8, 9, 9 * 5 * 5 - 200)
    assert human["detail"]["rpn"] == 64 and human["stage"] == "human"
    assert created["stage"] == "saboteur" and created["detail"]["locked"] == 0


# ── what the trace may hold ───────────────────────────────────────────────────

def test_the_writer_refuses_text_a_finding_that_is_not_an_id_and_unlisted_kinds_reasons_and_numbers():
    ok = trace._clean("score_set", "f_0123456789abcdef", None, 3, {"severity": 7, "rpn": 210.5})
    assert ok == {"severity": 7, "rpn": 210.5}
    for args in (("free text", None, None, None, {}), ("warning", None, SECRET, None, {}), ("warning", SECRET, None, None, {}),
                 ("warning", None, "repaired_output", None, {"note": 3}), ("warning", None, "repaired_output", None, {"line": SECRET}),
                 ("warning", None, "repaired_output", SECRET, {}), ("warning", None, "repaired_output", True, {})):
        with pytest.raises(trace.TraceRejected):
            trace._clean(*args)


def test_a_scan_with_planted_secrets_leaves_none_in_the_trace_and_a_refused_event_stores_nothing(h, monkeypatch):
    monkeypatch.setattr(pipeline, "run_surveyor", lambda code, business_context="": SystemContext(
        tiering={SECRET: "Tier 1"}, attack_surfaces=[SECRET], failure_domains=[]))
    secret_failure = failure(f"Leaks {SECRET}", f"a.py:1 `key = '{SECRET}'`")
    h.next_failures = [secret_failure]
    pipeline.run_fmea(f"# ── a.py ──\nkey = '{SECRET}'", workspace=SimpleNamespace(**{**vars(WS), "business_context": f"our key is {SECRET}"}), force_rerun=True)
    trace.begin("run-x", None, "gpt-5.1")
    trace.event("warning", stage="saboteur", reason=SECRET)                                    # refused: not stored
    trace.event("item_created", stage="saboteur", finding_id=SECRET)
    trace.end()
    dump = json.dumps([store._read(f"SELECT * FROM {t}") for t in ("trace_spans", "trace_events")])
    assert dump.count("sk-") == 0 and SECRET not in dump and "Leaks" not in dump and spans() and events()


# ── retention ─────────────────────────────────────────────────────────────────

def test_traces_follow_trace_retention_days_and_are_deleted_with_their_project(h):
    from core import settings
    assert settings.get_setting("trace_retention_days") == 180
    seed_baseline("saboteur", "gpt-5.1", n=2)
    store.add_event("old", None, None, "saboteur", None, "warning", "repaired_output", 1, None)
    store._write("UPDATE trace_events SET ts='2000-01-01T00:00:00'")
    h.scan([failure("A")])
    store.purge(180)
    assert all(r["run_id"] != "old" for r in spans()) and spans() and all(e["run_id"] != "old" for e in events())
    portfolio = db.create_portfolio("Other")
    project = db.create_project(portfolio["id"], "web", "https://github.com/acme/web")
    workspace_id = db.upsert_workspace(SimpleNamespace(customer="Other", project="web", function="", business_tier="Tier 1", user_type="b2b",
                                                       business_context="", customer_learning=True))
    store.add_event("r", None, workspace_id, "actuary", None, "warning", "repaired_output", 1, None)
    store.add_span(run_id="r", workspace_id=workspace_id, attempt=1, stage="actuary", started_at="2026-12-06T00:00:00", status="ok", model="m")
    db.delete_project(project["id"])
    assert store._read("SELECT * FROM trace_spans WHERE workspace_id=?", (workspace_id,)) == []
    assert store._read("SELECT * FROM trace_events WHERE workspace_id=?", (workspace_id,)) == []
    assert spans()                                                                              # another project's traces stay


# ── checkpoints, routes ───────────────────────────────────────────────────────

def test_a_resumed_scans_spans_say_which_work_came_from_a_checkpoint_and_which_attempt_they_belong_to(rig, monkeypatch):
    real = pipeline.run_saboteur
    state = {"once": True}
    def stops(*a, **k):
        if state["once"] and k.get("part") == (3, 3):
            state["once"] = False
            raise RuntimeError("saboteur broke")
        return real(*a, **k)
    monkeypatch.setattr(pipeline, "run_saboteur", stops)
    first = rig.start()
    assert job(first)["state"] == "failed"
    rig.resume(first)
    mine = [s for s in store.spans_for_job(first) if s["stage"] == "surveyor"]
    assert [(s["attempt"], s["from_checkpoint"]) for s in mine] == [(1, 0), (2, 1)]            # attempt two took the surveyor from its checkpoints
    assert [s["status"] for s in store.spans_for_job(first) if s["stage"] == "saboteur"] == ["error", "ok"]


def test_the_trace_and_chain_routes_answer_for_a_job_and_a_finding(rig):
    client = TestClient(__import__("api.main", fromlist=["app"]).app, headers=CSRF)
    first = rig.start()
    body = client.get(f"/api/scans/{first}/trace").json()
    assert [s["stage"] for s in body["spans"]][:3] == ["surveyor", "saboteur", "controls"] and body["scan_id"] == first
    assert any(e["kind"] == "score_set" for e in body["events"])
    event = next(e for e in body["events"] if e["kind"] == "score_set")
    chain = client.get(f"/api/workspace/{event['workspace_id']}/findings/{event['finding_id']}/chain").json()["chain"]
    assert [c["kind"] for c in chain][:2] == ["item_created", "score_set"]
    assert client.get("/api/scans/9999/trace").status_code == 404
