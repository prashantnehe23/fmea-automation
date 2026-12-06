"""B-074: the batch calls of a scan stage run together under a concurrency limit, results in batch order."""
import os
import threading
import time

import httpx
import openai
import pytest

from core import budget, llm, llm_replay, parallel, providers, settings
from memory import db
from tests.test_b073_record_replay import FakeClient
from tests.test_b063_spend_ceiling import BigClient
from tests.test_discovery_phase0 import BatchHarness
from test_finding_lifecycle import failure


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    for p in providers.PROVIDERS.values():
        monkeypatch.delenv(p["env_var"], raising=False)
    llm._clients.clear()
    settings.set_setting("active_model", "gpt-5.1")
    monkeypatch.setenv("FMEA_LLM_BACKOFF_S", "0")
    monkeypatch.delenv("FMEA_LLM_MODE", raising=False)
    monkeypatch.delenv("FMEA_BATCH_CONCURRENCY", raising=False)
    yield
    llm_replay._reset()


def use_client(monkeypatch, client):
    monkeypatch.setattr(llm, "_get_client", lambda pid: client)


def test_five_batches_take_no_more_than_1_3_times_the_slowest(monkeypatch):
    """Structural, not a timer: every call waits at a barrier for the other four, so the stage can finish only if all five
    batches are in flight together, which is a stage time of one batch (1.0x), well inside 1.3x. One thread at a time would
    time out at the barrier."""
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "5")
    gate = threading.Barrier(5, timeout=10)
    client = FakeClient(delay=0.05)
    inner = client.chat.completions.create
    def meets_the_others(**kw):
        gate.wait()                                        # BrokenBarrierError unless the five calls are in the air at once
        return inner(**kw)
    client.chat.completions.create = meets_the_others
    use_client(monkeypatch, client)
    started = time.monotonic()
    out = parallel.ordered_map(lambda i: llm.call_llm(f"batch prompt number {i}"), range(5))
    assert len(out) == 5 and gate.n_waiting == 0 and not gate.broken
    assert time.monotonic() - started < 5                  # sanity only: nothing tight on wall time


def test_with_fewer_threads_than_batches_the_barrier_proves_the_limit_matters(monkeypatch):
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "2")
    gate = threading.Barrier(5, timeout=0.3)
    client = FakeClient()
    client.chat.completions.create = lambda **kw: gate.wait()
    use_client(monkeypatch, client)
    with pytest.raises(threading.BrokenBarrierError):
        parallel.ordered_map(lambda i: llm.call_llm(f"batch prompt number {i}", ), range(5))


def test_default_limit_is_three_and_can_be_set(monkeypatch):
    assert parallel.limit() == 3
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "6"); assert parallel.limit() == 6
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "0"); assert parallel.limit() == 1
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "x"); assert parallel.limit() == 3


@pytest.mark.parametrize("limit", [1, 2, 3, 4])
def test_calls_in_flight_never_exceed_the_limit(monkeypatch, limit):
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", str(limit))
    now = peak = 0
    lock = threading.Lock()
    def work(i):
        nonlocal now, peak
        with lock:
            now += 1; peak = max(peak, now)
        time.sleep(0.03)
        with lock:
            now -= 1
        return i
    assert parallel.ordered_map(work, range(9)) == list(range(9))
    assert peak == limit                                  # the limit is used, and never passed


def test_results_come_back_in_batch_order_whatever_finishes_first(monkeypatch):
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "4")
    done = []
    def work(i):
        time.sleep(0.2 - i * 0.04)                        # the first batch is the slowest
        done.append(i)
        return f"batch {i}"
    out = parallel.ordered_map(work, range(5))
    assert out == [f"batch {i}" for i in range(5)] and done != list(range(5))     # they did finish out of order


def run_scan(monkeypatch, tmp_path, limit):
    """The real pipeline on 4 batches with scripted agents; the first batch is the slowest."""
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", str(limit))
    bh = BatchHarness(monkeypatch, tmp_path)
    delays = {}
    for stage, name in (("saboteur", "_saboteur"), ("controls", "_controls")):
        inner = getattr(bh, name)
        def slow(*a, _inner=inner, **k):
            code = a[0] if _inner.__name__ == "_saboteur" else a[1]
            time.sleep(0.05 * (3 - bh.codes.index(code)) if code in bh.codes else 0)
            return _inner(*a, **k)
        monkeypatch.setattr(__import__("workflows.fmea_pipeline", fromlist=["x"]), "run_saboteur" if stage == "saboteur" else "run_controls_assessor", slow)
    codes = [f"# ── {n}.py ──\nbatch {n}" for n in "abcd"]
    return bh.scan_batches([[failure(f"A{i}"), failure(f"Shared{i % 2}")] for i in range(4)], codes, persist=False)


def snapshot(result):
    return {k: [x.model_dump() for x in result[k]] for k in ("failures", "controls", "risks", "remediations", "validations")} | {
        "linkage": result["scenario_linkage"].model_dump(), "context": result["context"].model_dump()}


def test_findings_order_and_scores_equal_the_sequential_run(monkeypatch, tmp_path):
    sequential = snapshot(run_scan(monkeypatch, tmp_path / "a", 1))
    parallel_run = snapshot(run_scan(monkeypatch, tmp_path / "b", 4))
    assert [f["failure_mode"] for f in parallel_run["failures"]] == [f["failure_mode"] for f in sequential["failures"]]
    assert [r["rpn"] for r in parallel_run["risks"]] == [r["rpn"] for r in sequential["risks"]]
    assert set(parallel_run["context"]["tiering"]) == set(sequential["context"]["tiering"])       # the surveyor fake numbers by arrival
    for key in ("failures", "controls", "risks", "remediations", "validations", "linkage"):
        assert parallel_run[key] == sequential[key], key


def counters(limit, monkeypatch):
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", str(limit))
    use_client(monkeypatch, FakeClient(delay=0.02))
    llm.reset_call_count()
    with budget.ceiling("scan") as tracker:
        parallel.ordered_map(lambda i: llm.call_llm(f"batch prompt number {i}"), range(8))
    return llm.get_call_count(), llm.get_token_usage(), round(tracker.spent_usd, 8)


def test_call_counts_tokens_and_spend_equal_the_sequential_run(monkeypatch):
    sequential = counters(1, monkeypatch)
    assert sequential[0] == 8 and sequential[2] > 0
    assert counters(4, monkeypatch) == sequential


def test_with_a_spend_ceiling_the_overshoot_is_at_most_the_limit_in_calls(monkeypatch):
    client = BigClient(delay=0.05)                        # every call costs more than the whole ceiling
    use_client(monkeypatch, client)
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "3")
    settings.set_setting("spend_ceiling_scan_usd", 1.0)
    with pytest.raises(budget.BudgetReached):
        with budget.ceiling("scan"):
            parallel.ordered_map(lambda i: llm.call_llm(f"batch prompt number {i}"), range(10))
    assert 1 <= client.calls <= 3


def test_a_transient_error_in_one_batch_retries_only_that_call(monkeypatch):
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "3")
    monkeypatch.setenv("FMEA_LLM_MAX_ATTEMPTS", "3")
    client = FakeClient(delay=0.02)
    inner, failed, seen = client.chat.completions.create, [], []
    def flaky(**kw):
        prompt = kw["messages"][-1]["content"]
        seen.append(prompt.rsplit("\n\n", 1)[-1])
        if prompt.endswith("number 2") and not failed:
            failed.append(1)
            raise openai.APIConnectionError(request=httpx.Request("POST", "https://api.example.com"))
        return inner(**kw)
    client.chat.completions.create = flaky
    use_client(monkeypatch, client)
    llm.reset_call_count()
    out = parallel.ordered_map(lambda i: llm.call_llm(f"batch prompt number {i}"), range(5))
    assert len(out) == 5 and all(o.startswith("answer:") for o in out)
    assert len(seen) == 6 and seen.count("batch prompt number 2") == 2                    # five batches, one retry
    assert all(seen.count(f"batch prompt number {i}") == 1 for i in (0, 1, 3, 4))         # finished batches are not repeated
    assert llm.get_retry_count() == 1


def test_a_stop_in_one_batch_reaches_the_caller_and_unstarted_batches_do_not_run(monkeypatch):
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "2")
    ran = []
    def work(i):
        ran.append(i)
        time.sleep(0.05)
        if i == 0:
            raise budget.BudgetReached("limit")
        return i
    with pytest.raises(budget.BudgetReached):
        parallel.ordered_map(work, range(8))
    assert len(ran) < 8


def test_worker_threads_see_the_scans_stage_and_job(monkeypatch):
    from core import job_context, telemetry
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "3")
    token = job_context.bind(77)
    try:
        with telemetry.agent_span("surveyor"):
            seen = parallel.ordered_map(lambda i: (job_context.current_job(), telemetry.current_stage()), range(4))
    finally:
        job_context.unbind(token)
    assert seen == [(77, "surveyor")] * 4
