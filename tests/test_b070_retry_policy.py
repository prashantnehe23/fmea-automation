"""B-070: timeout and retry policy on every model call, tested with B-073 fault injection at `_create`."""
import os

import httpx
import openai
import pytest

from core import budget, llm, llm_replay, providers, settings, telemetry
from core.provider_block import ProviderBlocked
from memory import db
from tests.test_b073_record_replay import FakeClient, _stage, record

REQ = httpx.Request("POST", "https://api.example.com/v1/chat/completions")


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
    monkeypatch.setenv("FMEA_LLM_MAX_ATTEMPTS", "3")
    monkeypatch.delenv("FMEA_LLM_MODE", raising=False)
    yield
    monkeypatch.undo()
    os.environ.pop("FMEA_LLM_MODE", None)
    llm_replay._reset()


def replay(monkeypatch, **faults):
    record(["one prompt please"])
    monkeypatch.setenv("FMEA_LLM_MODE", "replay")
    for k, v in faults.items():
        monkeypatch.setenv("FMEA_LLM_FAULT_" + k.upper(), str(v))
    llm_replay._reset()


def test_two_transient_failures_then_success(monkeypatch):
    replay(monkeypatch, nth="1,2", kind="rate_limit")
    assert llm.call_llm("one prompt please").startswith("answer:")


def test_always_failing_raises_one_error_naming_stage_after_attempts(monkeypatch):
    replay(monkeypatch, rate=1, kind="timeout")
    with _stage("surveyor"), pytest.raises(llm.LLMCallFailed) as e:
        llm.call_llm("one prompt please")
    assert "surveyor" in str(e.value) and "3 attempts" in str(e.value)
    assert llm_replay.fault_calls() == 3


@pytest.mark.parametrize("kind", ["auth", "bad_request"])
def test_non_transient_errors_are_not_retried(monkeypatch, kind):
    replay(monkeypatch, rate=1, kind=kind)
    with pytest.raises(openai.OpenAIError):
        llm.call_llm("one prompt please")
    assert llm_replay.fault_calls() == 1


def test_provider_block_and_budget_are_not_retried(monkeypatch):
    attempts = []
    def blocked(**kw):
        attempts.append(1)
        raise openai.PermissionDeniedError("blocked", response=httpx.Response(403, request=REQ),
                                           body={"type": "guardrail_violation", "code": 1920, "message": "Request blocked by guardrail policy"})
    client = FakeClient(); client.chat.completions.create = blocked
    with pytest.raises(ProviderBlocked):
        llm._create(client, "openai", model="m", messages=[])
    def over(**kw):
        attempts.append(1)
        raise budget.BudgetReached("limit")
    client.chat.completions.create = over
    with pytest.raises(budget.BudgetReached):
        llm._create(client, "openai", model="m", messages=[])
    assert len(attempts) == 2


def test_replay_miss_is_not_retried(monkeypatch):
    record(["one prompt please"])
    monkeypatch.setenv("FMEA_LLM_MODE", "replay"); llm_replay._reset()
    with pytest.raises(llm_replay.ReplayMiss):
        llm.call_llm("something never recorded")
    assert llm_replay.fault_calls() == 0


def test_retries_appear_in_telemetry_and_in_scan_calls(monkeypatch):
    replay(monkeypatch, nth="1,2", kind="server")
    llm.reset_call_count()
    telemetry.set_scan_context(1, 1)
    with telemetry.agent_span("surveyor"):
        llm.call_llm("one prompt please")
    rows = db.get_db().execute("SELECT agent, error FROM telemetry").fetchall()
    retries = [r for r in rows if r[0] == "surveyor:retry"]
    assert len(retries) == 2 and all("500" in r[1] or "server" in r[1].lower() for r in retries)
    assert llm.get_call_count() == 3 and llm.get_retry_count() == 2        # 2 failed attempts + the answer


def test_client_has_timeout_and_no_sdk_retries(monkeypatch):
    providers.set_api_key("openai", "k")
    c = llm._get_client("openai")
    assert c.max_retries == 0 and c.timeout == llm.request_timeout()


def test_replay_miss_in_a_swallowing_agent_fails_the_stage_naming_it(monkeypatch):
    record(["x"])
    monkeypatch.setenv("FMEA_LLM_MODE", "replay"); llm_replay._reset()
    with pytest.raises(llm_replay.ReplayMiss) as e:
        with telemetry.agent_span("root_cause"):
            try:
                llm.call_llm("never recorded")
            except Exception:
                pass                       # what the agents do: carry on with a degraded result
    assert "root_cause" in str(e.value)


def test_replay_miss_through_the_real_agent_and_pipeline_fails_naming_the_stage(monkeypatch):
    from agents.root_cause_agent import run_root_cause_analyst
    from core.models import ControlAssessment, FailureMode
    from workflows.fmea_pipeline import run_fmea
    record(["x"])
    monkeypatch.setenv("FMEA_LLM_MODE", "replay"); llm_replay._reset()
    fm = FailureMode(failure_mode="A", attack_chain=["s1"], business_impact="i", blast_radius="b", trigger="t", evidence="a.py:1 `x`")
    ctrl = ControlAssessment(failure_mode="A", controls={}, control_maturity="Low", gaps=[])
    with pytest.raises(llm_replay.ReplayMiss) as e:            # the agent swallows the miss and degrades; the stage still fails
        with telemetry.agent_span("root_cause"):
            run_root_cause_analyst([fm], [ctrl])
    assert "root_cause" in str(e.value)
    llm_replay._reset()
    with pytest.raises(llm_replay.ReplayMiss) as e:            # the whole pipeline on an empty recording
        run_fmea("def handler(x):\n    return x\n", persist=False, force_rerun=True)
    assert "surveyor" in str(e.value)


def _swallowed_miss_in(stage):
    with telemetry.agent_span(stage):
        try:
            llm.call_llm("never recorded")
        except Exception:
            pass


def test_an_unswallowed_miss_fails_scan_one_and_scan_two_runs_clean(monkeypatch):
    record(["one prompt please"])
    monkeypatch.setenv("FMEA_LLM_MODE", "replay"); llm_replay._reset()
    with pytest.raises(llm_replay.ReplayMiss):                 # scan 1: the miss is not swallowed
        with telemetry.agent_span("surveyor"):
            llm.call_llm("never recorded")
    with telemetry.agent_span("surveyor"):                     # scan 2, same process: no stale miss
        assert llm.call_llm("one prompt please").startswith("answer:")


def test_a_swallowed_miss_fails_only_its_own_stage_and_scan(monkeypatch):
    import contextvars
    import threading
    record(["one prompt please"])
    monkeypatch.setenv("FMEA_LLM_MODE", "replay"); llm_replay._reset()
    with pytest.raises(llm_replay.ReplayMiss):
        _swallowed_miss_in("stage_a")
    with telemetry.agent_span("stage_b"):                      # a different stage afterwards is clean
        llm.call_llm("one prompt please")
    outcome = {}
    def other_scan():
        try:
            with telemetry.agent_span("other_scan"):
                llm.call_llm("one prompt please")
                started.set(); go.wait(5)
            outcome["other"] = "clean"
        except llm_replay.ReplayMiss:
            outcome["other"] = "polluted"
    started, go = threading.Event(), threading.Event()
    t = threading.Thread(target=contextvars.copy_context().run, args=(other_scan,))
    t.start(); started.wait(5)
    with pytest.raises(llm_replay.ReplayMiss):                 # a miss in this scan while the other is mid-stage
        _swallowed_miss_in("stage_c")
    go.set(); t.join()
    assert outcome["other"] == "clean"
    # worker threads of one stage share its list: a miss swallowed in a worker fails that stage
    def worker():
        try:
            llm.call_llm("never recorded")
        except Exception:
            pass
    with pytest.raises(llm_replay.ReplayMiss):
        with telemetry.agent_span("stage_d"):
            w = threading.Thread(target=contextvars.copy_context().run, args=(worker,)); w.start(); w.join()
