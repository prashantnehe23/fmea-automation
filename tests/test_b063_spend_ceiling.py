"""B-063: a spend ceiling on every kind of work that calls a model."""
import os
from types import SimpleNamespace

import httpx
import openai
import pytest
from fastapi.testclient import TestClient

from core import budget, llm, llm_replay, providers, settings
from memory import db
from tests.test_b073_record_replay import FakeClient, record
from tests.test_auth import CSRF, PASSWORD, _user, admin, app  # noqa: F401  (fixtures)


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
