"""B-060 (ADR-042): scans as durable jobs with one id and a bounded queue."""
import json
import re
import sqlite3
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import core.llm as llm
import memory.db as db
import workflows.fmea_pipeline as pipeline
from core import budget, job_context, scan_jobs
from memory import scan_jobs as store
from test_finding_lifecycle import Harness, failure, WS
from tests.test_b073_record_replay import FakeClient

CSRF = {"X-Requested-With": "fmea"}
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def jobs(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "fmea.db")
    import core.settings as settings
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    monkeypatch.setenv("FMEA_SCAN_WORKERS", "2")
    monkeypatch.setenv("FMEA_SCAN_QUEUE", "2")
    monkeypatch.setenv("FMEA_PR_CHECK_WORKERS", "1")
    scan_jobs.reset_for_tests()
    yield
    scan_jobs.reset_for_tests()


def wait_for(cond, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def state(job_id):
    return store.get(job_id, with_result=False)["state"]


def blocking_body(gate: threading.Event, result=None, started: threading.Event | None = None):
    def body(job_id, on_progress):
        if started:
            started.set()
        gate.wait(5)
        return (result or {"ok": job_id}), None
    return body


# ── a failure in any final write rolls everything back and names the write ─────────────────────────────────────────

def _counts(path):
    conn = sqlite3.connect(path)
    out = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("scenarios", "scans", "finding_events", "eval_history")}
    conn.close()
    return out


@pytest.mark.parametrize("target,step", [
    ("register_new_scenarios", "registry"),      # fails after writing the scenarios
    ("save_scan", "scan row"),
    ("mark_imported_used", "imported findings"),
    ("save_eval", "eval"),
    ("record_scan_outcome", "lifecycle"),
    ("fix_candidates", "lifecycle"),
])
def test_a_failure_in_any_final_write_leaves_nothing_and_fails_the_job_naming_the_write(monkeypatch, tmp_path, target, step):
    h = Harness(monkeypatch, tmp_path)
    before = _counts(db._DB_PATH) if db._DB_PATH.exists() else None
    if target == "register_new_scenarios":
        real = pipeline.register_new_scenarios
        monkeypatch.setattr(pipeline, target, lambda *a, **k: (real(*a, **k), (_ for _ in ()).throw(RuntimeError("disk full")))[1])
    elif target in ("save_scan", "mark_imported_used", "save_eval"):
        monkeypatch.setattr(pipeline._db, target, lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk full")))
    else:
        monkeypatch.setattr(pipeline, target, lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk full")))
    def body(job_id, on_progress):
        return h.scan([failure("Existing finding")], on_progress=on_progress), None
    handle = scan_jobs.submit("scan", body)
    with pytest.raises(scan_jobs.ScanCommitError) as e:
        handle.future.result(10)
    assert e.value.step == step
    job = store.get(handle.job_id)
    assert job["state"] == "failed" and job["error_stage"] == step and job["result"] is None
    after = _counts(db._DB_PATH)
    assert after["scenarios"] == after["scans"] == after["finding_events"] == after["eval_history"] == 0, after


# ── the stream only watches ───────────────────────────────────────────────────────────────────────────────────────

def test_closing_the_stream_mid_scan_does_not_stop_the_scan_and_reopening_shows_progress_and_result():
    import asyncio
    from api.main import app
    from api.sse import stream_job
    gate, started = threading.Event(), threading.Event()
    def body(job_id, on_progress):
        on_progress("surveyor")
        started.set()
        gate.wait(5)
        on_progress("saboteur")
        return {"failures": [], "risks": []}, None
    handle = scan_jobs.submit("scan", body)
    assert started.wait(5)

    async def watch_then_close():
        stream = stream_job(handle.job_id)
        frames = [await stream.__anext__(), await stream.__anext__()]       # init, then the surveyor stage
        await stream.aclose()                                                # the browser tab closes
        return frames
    frames = asyncio.run(watch_then_close())
    assert f'"job_id": {handle.job_id}' in frames[0] and '"surveyor"' in frames[1]
    assert state(handle.job_id) == "running"                                 # nothing stopped
    client = TestClient(app, headers=CSRF)
    assert client.get(f"/api/scans/{handle.job_id}").json()["stage"] == "surveyor"
    gate.set()
    assert wait_for(lambda: state(handle.job_id) == "completed")
    body_text = client.get(f"/api/scans/{handle.job_id}/events").text        # reopening: progress and the result
    assert '"stage": "surveyor"' in body_text and '"stage": "complete"' in body_text and f'"scan_id": {handle.job_id}' in body_text
    assert client.get(f"/api/scan/{handle.job_id}").status_code == 200       # the old path still answers for one release


def test_the_scan_route_returns_the_job_id_in_its_first_event(monkeypatch):
    from api.main import app
    monkeypatch.setattr("api.routers.scan.run_fmea", lambda code, **kw: {"failures": [], "risks": [], "workspace_id": None})
    text = TestClient(app, headers=CSRF).post("/api/scan", json={"code": "x"}).text
    first = json.loads(next(l for l in text.splitlines() if l.startswith("data:"))[5:])
    assert first["stage"] == "init" and isinstance(first["job_id"], int)
    assert f'"scan_id": {first["job_id"]}' in text


# ── bounded pool and queue ───────────────────────────────────────────────────────────────────────────────────────

def test_with_the_limit_at_two_the_third_scan_waits_queued_and_starts_when_one_finishes():
    gates = [threading.Event() for _ in range(3)]
    started = [threading.Event() for _ in range(3)]
    handles = [scan_jobs.submit("scan", blocking_body(gates[i], started=started[i])) for i in range(3)]
    assert started[0].wait(5) and started[1].wait(5)
    assert state(handles[2].job_id) == "queued" and not started[2].is_set()
    gates[0].set()
    assert started[2].wait(5) and wait_for(lambda: state(handles[2].job_id) == "running")
    for g in gates:
        g.set()
    assert wait_for(lambda: all(state(h.job_id) == "completed" for h in handles))


def test_a_full_queue_refuses_the_next_scan_with_a_plain_message(monkeypatch):
    from api.main import app
    gate = threading.Event()
    started = [threading.Event(), threading.Event()]
    for s in started:
        scan_jobs.submit("scan", blocking_body(gate, started=s))
    assert all(s.wait(5) for s in started)
    scan_jobs.submit("scan", blocking_body(gate))                 # waiting 1 of 2
    scan_jobs.submit("scan", blocking_body(gate))                 # waiting 2 of 2
    r = TestClient(app, headers=CSRF).post("/api/scan", json={"code": "x"})
    assert r.status_code == 429 and "queue is full" in r.json()["detail"]
    gate.set()


def test_a_pr_check_starts_at_once_while_the_main_pool_is_full_of_long_scans():
    gate = threading.Event()
    started = [threading.Event(), threading.Event()]
    for s in started:
        scan_jobs.submit("scan", blocking_body(gate, started=s))
    assert all(s.wait(5) for s in started)
    scan_jobs.submit("scan", blocking_body(gate))                 # one more waiting
    pr = scan_jobs.submit("pr_check", lambda job_id, on_progress: ({"verdict": "pass", "cost_usd": 0.0}, None))
    assert pr.future.result(5) == {"verdict": "pass", "cost_usd": 0.0}
    assert state(pr.job_id) == "completed" and store.get(pr.job_id)["kind"] == "pr_check"
    gate.set()


# ── restart ───────────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_restart_fails_unfinished_jobs_with_a_plain_reason_and_no_result_is_attributed_to_the_wrong_id():
    done = scan_jobs.submit("scan", lambda j, p: ({"failures": ["old result"]}, None))
    done.future.result(5)
    running = store.create("scan", None, None)
    store.mark_started(running)
    queued = store.create("scan", None, None)
    scan_jobs.reset_for_tests()                                   # the process is gone: no broker, no pool
    assert scan_jobs.recover() == 2
    for job_id in (running, queued):
        job = store.get(job_id)
        assert job["state"] == "failed" and "restarted" in job["error_message"] and job["result"] is None
        events = list(scan_jobs.stream_events(job_id))
        assert events and events[0][0]["stage"] == "error" and "restarted" in events[0][0]["msg"]
    assert store.get(done.job_id)["state"] == "completed" and store.get(done.job_id)["result"] == {"failures": ["old result"]}
    fresh = scan_jobs.submit("scan", lambda j, p: ({"failures": ["new result"]}, None))
    fresh.future.result(5)
    assert fresh.job_id > queued                                  # ids are rows, never reused counters
    assert store.get(running)["result"] is None and store.get(fresh.job_id)["result"] == {"failures": ["new result"]}


# ── cancel ───────────────────────────────────────────────────────────────────────────────────────────────────────

def test_cancel_stops_further_model_calls_within_one_in_flight_call(monkeypatch):
    client = FakeClient()
    in_flight, release = threading.Event(), threading.Event()
    real = client._create
    def second_call_waits(**kw):
        if client.calls == 1:
            in_flight.set()
            release.wait(5)
        return real(**kw)
    client.chat.completions.create = second_call_waits
    monkeypatch.setattr(llm, "_get_client", lambda pid: client)
    def body(job_id, on_progress):
        for i in range(10):
            llm.call_llm(f"prompt number {i} please")
        return {"done": True}, None
    handle = scan_jobs.submit("scan", body)
    assert in_flight.wait(5)                                      # call 2 is in flight
    assert scan_jobs.cancel(handle.job_id) == "cancelling"
    release.set()
    with pytest.raises(job_context.ScanCancelled):
        handle.future.result(5)
    assert client.calls == 2                                      # the in-flight call finished; no third call started
    assert state(handle.job_id) == "cancelled"


def test_cancelling_a_queued_job_cancels_it_at_once_and_it_never_runs():
    gate = threading.Event()
    started = [threading.Event(), threading.Event()]
    for s in started:
        scan_jobs.submit("scan", blocking_body(gate, started=s))
    assert all(s.wait(5) for s in started)
    ran = []
    waiting = scan_jobs.submit("scan", lambda j, p: ran.append(1) or ({}, None))
    assert scan_jobs.cancel(waiting.job_id) == "cancelled"
    gate.set()
    with pytest.raises(job_context.ScanCancelled):
        waiting.future.result(5)
    assert ran == [] and state(waiting.job_id) == "cancelled"


# ── no route reads the in-memory store ───────────────────────────────────────────────────────────────────────────

def test_no_route_reads_scan_store():
    offenders = []
    for folder in ("api", "core", "agents", "workflows", "memory"):
        for path in (ROOT / folder).rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            if re.search(r"\bscan_store\b|\bnext_scan_id\b", text):
                offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []


# ── a budget-stopped scan is a stored result, never a registry, cache or learning change ────────────────────────

def test_a_budget_stopped_partial_result_is_the_jobs_result_and_changes_nothing_else(monkeypatch, tmp_path):
    import memory.workspace_store as ws_store
    from api.store import finish_scan_result
    h = Harness(monkeypatch, tmp_path)
    touched = []
    monkeypatch.setattr(ws_store, "cache_result", lambda *a, **k: touched.append("cache"))
    monkeypatch.setattr(ws_store, "update_from_run", lambda *a, **k: touched.append("learning"))
    def stop_at_actuary(stage):
        if stage == "actuary":
            raise budget.BudgetReached("The spend limit of $5.00 was reached.")
    def body(job_id, on_progress):
        result = h.scan([failure("Existing finding")], on_progress=lambda s: (on_progress(s), stop_at_actuary(s)))
        return finish_scan_result(result, "code v1"), None
    handle = scan_jobs.submit("scan", body)
    handle.future.result(10)
    job = store.get(handle.job_id)
    assert job["state"] == "completed" and job["budget_reached"] == 1 and job["result"]["budget_reached"] is True
    assert [f["failure_mode"] for f in job["result"]["failures"]] == ["Existing finding"]
    conn = sqlite3.connect(db._DB_PATH)
    assert conn.execute("SELECT COUNT(*) FROM scenarios").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM scans").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM scan_snapshots").fetchone()[0] == 0
    conn.close()
    assert touched == []


def test_a_finished_jobs_copy_of_the_code_follows_source_retention(monkeypatch):
    from core import retention
    handle = scan_jobs.submit("scan", lambda j, p: ({"failures": []}, None), source="secret code", workspace={"customer": "a"})
    handle.future.result(5)
    assert store.get(handle.job_id)["source_text"] == "secret code"
    monkeypatch.setattr(retention, "retention_days", lambda: 0)
    retention.purge_now()                                            # 0 days: everything older than now goes
    assert store.get(handle.job_id)["source_text"] is None and store.get(handle.job_id)["state"] == "completed"
    monkeypatch.setattr(retention, "retention_days", lambda: 0)
    second = scan_jobs.submit("scan", lambda j, p: ({"failures": []}, None), source="more code")
    second.future.result(5)
    assert store.get(second.job_id)["source_text"] is None          # retention 0: never kept


def test_a_cancel_during_the_crypto_stage_stops_its_model_call_and_the_scan(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    client = FakeClient()
    monkeypatch.setattr(llm, "_get_client", lambda pid: client)
    monkeypatch.setattr(pipeline.crypto_stage, "run", lambda code, scope: llm.call_llm("the crypto context pass prompt"))
    def body(job_id, on_progress):
        def progress(stage):
            on_progress(stage)
            if stage == "crypto":
                scan_jobs.cancel(job_id)              # a person pressed cancel as the crypto stage began
        return h.scan([failure("Existing finding")], on_progress=progress), None
    handle = scan_jobs.submit("scan", body)
    with pytest.raises(job_context.ScanCancelled):
        handle.future.result(10)
    assert client.calls == 0 and state(handle.job_id) == "cancelled"
    assert store.get(handle.job_id)["error_stage"] == "crypto"
