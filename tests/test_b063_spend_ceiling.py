"""B-063: a spend ceiling on every kind of work that calls a model."""
import os
from types import SimpleNamespace

import httpx
import openai
import pytest
from fastapi.testclient import TestClient

from core import budget, llm, llm_replay, providers, settings
from memory import db, spend_log
from tests.test_b073_record_replay import FakeClient, record
from tests.test_auth import CSRF, PASSWORD, _user, admin, app  # noqa: F401  (fixtures)
from tests.test_pr_check import ph  # noqa: F401  (fixture)


class BigClient(FakeClient):
    """Every call costs about USD 1.25 on gpt-5.1 (1M prompt tokens)."""
    def _create(self, **kw):
        r = super()._create(**kw)
        r.usage = SimpleNamespace(prompt_tokens=1_000_000, completion_tokens=0)
        return r


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    for p in providers.PROVIDERS.values():
        monkeypatch.delenv(p["env_var"], raising=False)
    llm._clients.clear()
    settings.set_setting("active_model", "gpt-5.1")
    monkeypatch.setenv("FMEA_LLM_RECORDING_DIR", str(tmp_path / "rec"))
    monkeypatch.setenv("FMEA_LLM_REPLAY_SCALE", "0")
    monkeypatch.setenv("FMEA_LLM_BACKOFF_S", "0")
    monkeypatch.delenv("FMEA_LLM_MODE", raising=False)
    yield
    monkeypatch.undo()
    os.environ.pop("FMEA_LLM_MODE", None)
    llm_replay._reset()


class Seen(BaseException):      # not an Exception: agents catch those and carry on
    pass


def capture(monkeypatch, target, name):
    """Replace target.name so it records the active tracker and stops the entry point there."""
    seen = {}
    def stub(*a, **k):
        seen["tracker"] = budget._tracker.get()
        raise Seen
    monkeypatch.setattr(target, name, stub)
    return seen


def test_every_model_calling_entry_point_runs_under_a_ceiling(monkeypatch):
    import agents.remediator as remediator
    import core.chat as chat
    import core.fix_proposal as fix_proposal
    import core.workspace as workspace
    import workflows.fmea_pipeline as pipeline
    from core.models import FailureMode, RemediationPlan, RiskScore

    settings.set_setting("spend_ceiling_scan_usd", 3.0)
    settings.set_setting("spend_ceiling_request_usd", 0.5)
    fm = FailureMode(failure_mode="A", attack_chain=["s"], business_impact="i", blast_radius="b", trigger="t", evidence="a.py:1 `x`")
    risk = RiskScore(failure_mode="A", severity=5, occurrence=5, detection=5, rpn=125, priority="High", justification="j",
                     severity_rationale="", occurrence_rationale="", detection_rationale="")
    plan = RemediationPlan(failure_mode="A", fixes=["f"], monitoring=[], resilience_upgrades=[])
    ws = SimpleNamespace(customer="c", project="p", function="f", business_tier="t", user_type="u", business_context="")
    calls = {
        "full scan / GitHub scan (run_fmea)": (3.0, capture(monkeypatch, pipeline, "reset_call_count"),
                                              lambda: pipeline.run_fmea("code", force_rerun=True, persist=False)),
        "remediate (apply_and_rescan)": (3.0, capture(monkeypatch, remediator, "generate_fix"),
                                         lambda: remediator.apply_and_rescan([fm], [plan], [risk], "code")),
        "fix proposal": (0.5, capture(monkeypatch, fix_proposal, "pick_context"),
                         lambda: fix_proposal.propose(fm, {}, {"a.py": "x"})),
        "business context": (0.5, capture(monkeypatch, llm, "call_llm"),
                             lambda: workspace.enrich_business_context(ws, "code")),
    }
    for name, (limit, seen, run) in calls.items():
        with pytest.raises(Seen):
            run()
        assert seen["tracker"] is not None and seen["tracker"].limit_usd == limit, name
    # chat: the turn carries its tracker, which every driver activates (prepare_turn itself is guarded for history folding)
    assert hasattr(chat.prepare_turn, "__wrapped__")
    assert chat.TurnContext.__dataclass_fields__["tracker"]


def test_chat_pump_and_blocking_turn_run_under_the_turns_tracker(monkeypatch):
    import core.chat as chat
    from api.routers.chat import _Pump
    tracker = budget.new_tracker("request")
    seen = []
    def gen():
        seen.append(budget._tracker.get())
        yield {"type": "done"}
    pump = _Pump(gen(), tracker)
    pump.next()
    assert seen == [tracker] and budget._tracker.get() is None
    ctx = SimpleNamespace(tracker=tracker)
    monkeypatch.setattr(chat, "prepare_turn", lambda w, t: ctx)
    monkeypatch.setattr(chat, "run_turn", lambda c, streaming: iter([seen.append(budget._tracker.get()) or {"type": "done"}]))
    chat.chat_turn(1, "hi")
    assert seen[-1] is tracker


def test_a_scan_stops_within_one_call_of_its_ceiling(monkeypatch):
    client = BigClient()
    monkeypatch.setattr(llm, "_get_client", lambda pid: client)
    settings.set_setting("spend_ceiling_scan_usd", 1.0)
    with pytest.raises(budget.BudgetReached):
        with budget.ceiling("scan"):
            llm.call_llm("first prompt please")        # crosses the ceiling: raises, no second call can start
    with pytest.raises(budget.BudgetReached):
        with budget.ceiling("scan") as t:
            budget._tracker.get().reached = True
            llm.call_llm("second prompt please")
    assert client.calls == 1


def test_a_request_can_only_lower_the_ceiling_and_an_outer_limit_wins(monkeypatch):
    settings.set_setting("spend_ceiling_scan_usd", 5.0)
    assert budget.default_ceiling("scan", 1.0) == 1.0
    assert budget.default_ceiling("scan", 50.0) == 5.0
    with budget.spend_limit(0.25):
        with budget.ceiling("scan") as inner:
            assert inner.limit_usd == 0.25               # the pull-request check's own limit is kept


def test_a_retry_does_not_start_once_the_ceiling_is_reached(monkeypatch):
    attempts = []
    def flaky(**kw):
        attempts.append(1)
        budget._tracker.get().reached = True              # another call crossed the ceiling meanwhile
        raise openai.InternalServerError("boom", response=httpx.Response(500, request=httpx.Request("POST", "https://x")), body=None)
    client = FakeClient(); client.chat.completions.create = flaky
    monkeypatch.setattr(llm, "_get_client", lambda pid: client)
    with pytest.raises(budget.BudgetReached):
        with budget.spend_limit(1.0):
            llm.call_llm("one prompt please")
    assert len(attempts) == 1


def test_replay_stops_at_the_same_call_as_the_recorded_run(monkeypatch):
    prompts = [f"analyse file number {i} please" for i in range(5)]
    big = BigClient()
    def run(limit):
        llm.reset_call_count()
        done = 0
        try:
            with budget.spend_limit(limit):
                for p in prompts:
                    llm.call_llm(p); done += 1
        except budget.BudgetReached:
            pass
        return done, llm.get_call_count()
    os.environ["FMEA_LLM_MODE"] = "record"; llm_replay._reset()
    monkeypatch.setattr(llm, "_get_client", lambda pid: big)
    recorded = run(2.5)                                    # each call costs about 1.25: the second crosses
    monkeypatch.setenv("FMEA_LLM_MODE", "replay"); llm_replay._reset()
    assert run(2.5) == recorded and recorded[1] == 2


def test_only_administrators_change_the_ceilings(app, admin):  # noqa: F811
    dev = _user(admin, "dana", "developer")
    assert dev.get("/api/settings/spend").status_code == 200
    assert dev.patch("/api/settings/spend", json={"scan_usd": 100}).status_code == 403
    r = admin.patch("/api/settings/spend", json={"scan_usd": 7.5})
    assert r.status_code == 200 and r.json()["scan_usd"] == 7.5 and settings.get_setting("spend_ceiling_scan_usd") == 7.5
    assert admin.patch("/api/settings/spend", json={"scan_usd": 0}).status_code == 422


def test_scan_request_lowers_the_ceiling_and_a_reached_ceiling_is_a_plain_message(monkeypatch):
    from api.main import app as application
    seen = {}
    def fake_run(*a, **k):
        seen["limit"] = budget._tracker.get().limit_usd
        raise budget.BudgetReached("The spend limit of $1.00 was reached.")
    monkeypatch.setattr("api.routers.scan.run_fmea", fake_run)
    settings.set_setting("spend_ceiling_scan_usd", 5.0)
    body = TestClient(application, headers=CSRF).post("/api/scan", json={"code": "x", "max_spend_usd": 1.0}).text
    assert seen["limit"] == 1.0 and '"code": "budget_reached"' in body and "Nothing more was spent" in body
    TestClient(application, headers=CSRF).post("/api/scan", json={"code": "x", "max_spend_usd": 50.0})
    assert seen["limit"] == 5.0


def _fake_agents(monkeypatch):
    """Deterministic stand-ins for every model-calling stage; returns the names of the stages in the order they are patched."""
    import agents.llm_judge as judge
    import workflows.fmea_pipeline as pipeline
    from core.models import ControlAssessment, FailureMode, RemediationPlan, RiskScore, RootCause, ScenarioLinkageReport, SystemContext, ValidationResult
    fms = [FailureMode(failure_mode=n, attack_chain=["s"], business_impact="i", blast_radius="b", trigger="t", evidence="a.py:1 `x`")
           for n in ("First", "Second")]
    monkeypatch.setattr(pipeline, "run_surveyor", lambda *a, **k: SystemContext(tiering={"a": "1"}, attack_surfaces=[], failure_domains=[]))
    monkeypatch.setattr(pipeline, "run_saboteur", lambda *a, **k: list(fms))
    monkeypatch.setattr(pipeline, "_assess", lambda fs, pc: ([ScenarioLinkageReport(explanations=[])], [
        ControlAssessment(failure_mode=f.failure_mode, controls={}, control_maturity="Low", gaps=[]) for f in fs]))
    monkeypatch.setattr(pipeline, "run_root_cause_analyst", lambda fs, cs: [RootCause(failure_mode=f.failure_mode, primary="code") for f in fs])
    monkeypatch.setattr(pipeline, "score_all_failures", lambda fs, cs, ctx, **k: [
        RiskScore(failure_mode=f.failure_mode, severity=6, occurrence=5, detection=4, rpn=120, priority="High", justification="j",
                  severity_rationale="", occurrence_rationale="", detection_rationale="") for f in fs])
    monkeypatch.setattr(pipeline, "run_sre_agent", lambda f, c, r, **k: RemediationPlan(failure_mode=f.failure_mode, fixes=["fix it"]))
    monkeypatch.setattr(pipeline, "run_validator", lambda fs, rs: [ValidationResult(failure_mode=f.failure_mode, verdict="ok") for f in fs])
    monkeypatch.setattr(pipeline, "run_llm_judge", lambda *a, **k: [judge._empty_verdict(x) for x in judge._JUDGED_AGENTS])
    return pipeline


def _run(pipeline, **kw):
    return pipeline.run_fmea("def f():\n    pass\n", persist=False, force_rerun=True,
                             scope={"manifest": [], "summary": {"examined": 1, "not_examined": 3}}, **kw)


STOPS = ["surveyor", "saboteur", "controls", "root_cause", "actuary", "sre", "validator", "llm_judge", "eval"]


@pytest.mark.parametrize("stage", STOPS)
def test_a_scan_stopped_at_every_stage_returns_exactly_what_was_produced_before_it(monkeypatch, stage):
    from core.partial_result import STAGES
    pipeline = _fake_agents(monkeypatch)
    full = _run(pipeline)
    announced = []
    def on_progress(name):
        announced.append(name)
        if name == stage:
            raise budget.BudgetReached("The spend limit of $5.00 was reached.")
    if stage == "llm_judge":                              # not announced as an event: stop in the judge itself
        monkeypatch.setattr(pipeline, "run_llm_judge", lambda *a, **k: (_ for _ in ()).throw(budget.BudgetReached("limit")))
        on_progress = None
    result = _run(pipeline, on_progress=on_progress)
    done = STAGES.index(stage)
    assert result["budget_reached"] is True and result["stages_not_run"] == STAGES[done:]
    assert result["db_scan_id"] is None
    # findings exist once the saboteur has finished; per-finding results once their stage has finished
    assert [f.failure_mode for f in result["failures"]] == ([f.failure_mode for f in full["failures"]] if done > STAGES.index("saboteur") else [])
    names = result["failures"]
    have = lambda last: done > STAGES.index(last)        # noqa: E731
    real_controls = [c.control_maturity for c in result["controls"]] == ["Low"] * len(names) if names else True
    assert real_controls == (have("controls") or not names)
    assert [r.rpn for r in result["risks"]] == ([r.rpn for r in full["risks"]] if have("actuary") else [0] * len(names))
    assert [r.budget_stopped for r in result["risks"]] == [not have("actuary")] * len(names)
    assert [p.fixes for p in result["remediations"]] == ([p.fixes for p in full["remediations"]] if have("sre") else [[]] * len(names))
    assert [v.verdict for v in result["validations"]] == ([v.verdict for v in full["validations"]] if have("validator") else [""] * len(names))
    assert (result["judge_verdicts"] == full["judge_verdicts"]) if stage == "eval" else (result["judge_verdicts"] == [])


def test_a_scan_stopped_before_any_finding_is_a_result_not_an_error(monkeypatch):
    pipeline = _fake_agents(monkeypatch)
    monkeypatch.setattr(pipeline, "run_saboteur", lambda *a, **k: (_ for _ in ()).throw(budget.BudgetReached("limit")))
    result = _run(pipeline)
    assert result["budget_reached"] and result["failures"] == [] and result["stages_not_run"][0] == "saboteur"
    from api.schemas import serialize_result
    assert serialize_result(result)["budget_reached"] is True


def test_the_pull_request_check_still_sees_the_budget_exception(monkeypatch):
    pipeline = _fake_agents(monkeypatch)
    monkeypatch.setattr(pipeline, "run_saboteur", lambda *a, **k: (_ for _ in ()).throw(budget.BudgetReached("limit")))
    with pytest.raises(budget.BudgetReached):
        _run(pipeline, keep_partial=False)


def test_the_daily_project_ceiling_refuses_a_new_scan_with_a_plain_message(monkeypatch):
    from api.main import app as application
    ran = []
    monkeypatch.setattr("api.routers.scan.run_fmea", lambda *a, **k: ran.append(1) or (_ for _ in ()).throw(Seen))
    settings.set_setting("spend_ceiling_day_usd", 2.0)
    ws = {"customer": "Acme", "project": "Pay", "function": "f", "business_tier": "t", "user_type": "u"}
    from api.store import build_workspace
    wid = db.upsert_workspace(build_workspace(__import__("api.schemas", fromlist=["WorkspaceIn"]).WorkspaceIn(**ws)))
    spend_log.add_spend(wid, 2.5)
    body = TestClient(application, headers=CSRF).post("/api/scan", json={"code": "x", "workspace": ws}).text
    assert '"code": "daily_budget_reached"' in body and "daily spend limit" in body and "Try again tomorrow" in body
    assert ran == []                                     # refused before anything ran


def test_scan_spend_is_added_to_the_day_and_capped_at_what_is_left(monkeypatch):
    from core.workspace import WorkspaceContext
    ws = WorkspaceContext(customer="Acme", project="Pay", function="f", business_tier="t", user_type="u", business_context="")
    wid = db.upsert_workspace(ws)
    settings.set_setting("spend_ceiling_day_usd", 10.0)
    settings.set_setting("spend_ceiling_scan_usd", 5.0)
    spend_log.add_spend(wid, 7.0)
    seen = {}
    def spend():
        budget.record("gpt-5.1", 400_000, 0)
        seen["spent"] = budget._tracker.get().spent_usd
        return budget._tracker.get().limit_usd
    assert budget.run_scan(None, ws, spend) == 3.0       # 10 - 7 left today, below the 5.00 scan ceiling
    assert seen["spent"] > 0 and abs(spend_log.spend_today(wid) - (7.0 + seen["spent"])) < 1e-9


def test_a_scan_stopped_while_saving_to_the_registry_lists_only_the_last_stages(monkeypatch, tmp_path):
    from core.partial_result import STAGES
    from core.workspace import WorkspaceContext
    pipeline = _fake_agents(monkeypatch)
    monkeypatch.setattr(pipeline, "update_from_run", lambda *a, **k: None) if hasattr(pipeline, "update_from_run") else None
    monkeypatch.setattr("memory.workspace_store.update_from_run", lambda *a, **k: None)
    ws = WorkspaceContext(customer="Acme", project="Pay", function="f", business_tier="t", user_type="u", business_context="",
                          customer_learning=False)
    def on_progress(name):
        if name == "registry":
            raise budget.BudgetReached("limit")
    result = pipeline.run_fmea("def f():\n    pass\n", workspace=ws, force_rerun=True, on_progress=on_progress)
    assert result["stages_not_run"] == STAGES[STAGES.index("registry"):] == ["registry", "eval"]
    assert [f.failure_mode for f in result["failures"]] == ["First", "Second"] and result["db_scan_id"] is None
    assert [p.fixes for p in result["remediations"]] == [["fix it"]] * 2 and len(result["judge_verdicts"]) > 0


def test_a_pull_request_check_refused_by_the_daily_ceiling_is_neutral_and_spends_nothing(ph, monkeypatch):
    from test_finding_lifecycle import failure
    from core import pr_check
    ws = ph.baseline([failure("Existing finding")])
    settings.set_setting("spend_ceiling_day_usd", 25.0)
    spend_log.add_spend(ws, 30.0)
    monkeypatch.setattr(pr_check, "run_fmea", lambda *a, **k: pytest.fail("the model must not be called"))
    out = ph.check([failure("New finding")])
    assert out["verdict"] == "neutral" and out["daily_limit_reached"] is True and out["new"] == []
    assert "daily spend limit" in out["summary"] and "No verdict" in out["summary"] and "Try again tomorrow" in out["comment_markdown"]


def test_a_pull_request_checks_spend_is_added_to_the_day_and_capped_at_what_is_left(ph, monkeypatch):
    from test_finding_lifecycle import failure
    from core import pr_check
    ws = ph.baseline([failure("Existing finding")])
    settings.set_setting("spend_ceiling_day_usd", 10.0)
    spend_log.add_spend(ws, 9.9)
    real, seen = pr_check.run_fmea, {}
    def spending(*a, **k):
        seen["limit"] = budget._tracker.get().limit_usd
        budget.record("gpt-5.1", 40_000, 0)             # about USD 0.05 to 0.08
        return real(*a, **k)
    monkeypatch.setattr(pr_check, "run_fmea", spending)
    out = ph.check([failure("New finding")])
    assert abs(seen["limit"] - 0.1) < 1e-9 and out["cost_usd"] > 0
    assert abs(spend_log.spend_today(ws) - (9.9 + out["cost_usd"])) < 1e-3
