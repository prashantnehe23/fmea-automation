"""B-067 (operator observability, diagnostic bundle) and B-098 phase 3 (the agent performance view): the backend."""
import json
import logging

import pytest

import core.llm as llm
import core.settings as settings
import memory.db as db
import workflows.fmea_pipeline as pipeline
from core import agent_performance, logs, providers, retention
from memory import agent_score_store, scan_jobs as store, trace_store
from tests.test_auth import PASSWORD, _user, admin, app  # noqa: F401  (fixtures)
from tests.test_b071_checkpoints import rig, wait_done  # noqa: F401  (fixtures)

SECRET = "sk-PLANTED-SECRET-0123456789"


# ── structured logs ───────────────────────────────────────────────────────────

def test_every_scan_failure_is_logged_once_with_run_id_project_stage_and_code_and_nothing_secret(rig, monkeypatch, caplog):
    def boom(*a, **k):
        raise RuntimeError(f"the model said key={SECRET} and quoted 'def pay(): return card_number'")
    monkeypatch.setattr(pipeline, "run_saboteur", boom)
    with caplog.at_level(logging.INFO):
        job_id = rig.start()
    records = [r for r in caplog.records if getattr(r, "event", None) == "scan_failed"]
    assert len(records) == 1
    r = records[0]
    assert (r.job_id, r.stage, r.code, r.exc_type, r.project) == (job_id, "saboteur", "scan_failed", "RuntimeError", "Shop / api")
    assert r.run_id and r.where.startswith("test_b067_ops_and_agent_view.py:") and r.kind == "github_scan"
    assert SECRET not in caplog.text and "card_number" not in caplog.text            # nothing of the exception's text, the code or a key
    line = json.loads(logs.JsonFormatter().format(r))
    assert line["event"] == "scan_failed" and line["run_id"] == r.run_id and line["level"] == "ERROR" and line["ts"]


def test_a_provider_block_is_one_record_with_its_code_and_no_exception_text(rig, monkeypatch, caplog):
    from core.provider_block import ProviderBlocked
    def blocked(*a, **k):
        raise ProviderBlocked("openai", "gpt-5.1", "saboteur")
    monkeypatch.setattr(pipeline, "run_saboteur", blocked)
    with caplog.at_level(logging.INFO):
        job_id = rig.start()
    records = [r for r in caplog.records if getattr(r, "event", None) == "scan_failed"]
    assert [(r.job_id, r.code, r.exc_type, r.stage) for r in records] == [(job_id, "provider_blocked", "ProviderBlocked", "saboteur")]
    assert "blocked the request" not in caplog.text and "gpt-5.1" not in caplog.text            # the exception's own text is not logged anywhere
    assert [r for r in caplog.records if r.levelno >= logging.WARNING and r.name.startswith("core.")] == []


def test_a_budget_stop_is_a_partial_result_and_not_a_logged_failure(rig, monkeypatch, caplog):
    from core import budget
    def stop(*a, **k):
        raise budget.BudgetReached(f"The spend limit was reached {SECRET}")
    monkeypatch.setattr(pipeline, "run_surveyor", stop)
    with caplog.at_level(logging.INFO):
        rig.start()                                                                    # a budget stop is a partial result, not a failed job
    assert [r for r in caplog.records if getattr(r, "event", None) == "scan_failed"] == []


# ── the operations page ───────────────────────────────────────────────────────

def seed_failed_job(workspace_id=None, source=f"password = '{SECRET}'"):
    job_id = store.create("scan", workspace_id, None)
    store.save_run(job_id, source, {"business_context": f"our key is {SECRET}"}, {"max_spend_usd": None})
    store.finish(job_id, "failed", error_stage="saboteur", error_message="The scan failed. The details are in the API server log.", source=source)
    return job_id


def test_the_operations_summary_shows_failures_providers_queue_and_retention_to_administrators_only(app, admin):  # noqa: F811
    providers.set_api_key("openai", SECRET)
    seed_failed_job()
    retention.purge_now()
    body = admin.get("/api/ops/summary").json()
    assert [f["stage"] for f in body["failures"]] == ["saboteur"] and body["failures"][0]["message"].startswith("The scan failed")
    assert {p["id"] for p in body["providers"]} >= {"openai", "mistral"} and next(p for p in body["providers"] if p["id"] == "openai")["configured"] is True
    assert body["queue"]["workers"] >= 1 and body["queue"]["running"] == 0 and body["retention"]["at"] and body["version"]
    assert SECRET not in json.dumps(body)
    for role in ("security_engineer", "developer", "risk_manager", "viewer"):
        who = _user(admin, f"u_{role}", role)
        assert who.get("/api/ops/summary").status_code == 403, role
        assert who.get("/api/ops/bundle").status_code == 403, role
    anonymous = type(admin)(admin.app, headers=admin.headers)
    assert anonymous.get("/api/ops/summary").status_code == 401


def test_the_diagnostic_bundle_holds_no_key_token_source_or_finding_text(app, admin):  # noqa: F811
    providers.set_api_key("openai", SECRET)
    token = admin.post("/api/tokens", json={"name": "ci"}).json()["token"]
    ws = db.upsert_workspace(type("W", (), {"customer": "Acme", "project": "Pay", "function": "", "business_tier": "Tier 1", "user_type": "b2b",
                                           "business_context": f"context with {SECRET}", "customer_learning": True})())
    seed_failed_job(ws)
    trace_store.add_span(run_id="r", workspace_id=ws, attempt=1, stage="saboteur", started_at="2026-12-06T00:00:00", duration_ms=10, status="ok",
                         model="gpt-5.1", provider="openai", prompt_version="v", prompt_tokens=1, completion_tokens=1, cost_usd=0.1, repairs=1, truncated=0, from_checkpoint=0)
    trace_store.add_event("r", None, ws, "saboteur", None, "warning", "repaired_output", 1, None)
    r = admin.get("/api/ops/bundle")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    text = r.text
    for planted in (SECRET, token, PASSWORD, "password =", "business_context", "def "):
        assert planted not in text, planted
    body = r.json()
    assert {"version", "schema_version", "failures", "providers", "queue", "settings", "stage_totals", "warnings"} <= set(body)
    assert "api_keys" not in body["settings"] and body["schema_version"] >= 10
    assert body["stage_totals"][0]["stage"] == "saboteur" and body["warnings"][0]["reason"] == "repaired_output"


# ── the agent performance view ────────────────────────────────────────────────

def span(stage, model, version, day, duration=100.0, cost=0.1, repairs=0, run="r1"):
    trace_store.add_span(run_id=run, workspace_id=1, attempt=1, stage=stage, started_at=f"{day}T10:00:00", duration_ms=duration, status="ok", model=model,
                         provider="p", prompt_version=version, prompt_tokens=10, completion_tokens=10, cost_usd=cost, items_in=1, items_out=1,
                         repairs=repairs, truncated=0, from_checkpoint=0)


def score(agent, source, value, model, version, day):
    agent_score_store.add_scores([dict(agent=agent, source=source, score=value, model=model, prompt_version=version)])
    trace_store._write("UPDATE agent_scores SET created_at=? WHERE id=(SELECT MAX(id) FROM agent_scores)", (f"{day}T11:00:00",))


@pytest.fixture
def history(app):  # noqa: F811
    from datetime import date, timedelta
    d1, d2 = (date.today() - timedelta(days=3)).isoformat(), date.today().isoformat()
    for i in range(3):
        span("saboteur", "m1", "v1", d1, duration=100, cost=0.10, run=f"a{i}")
        score("saboteur", "rule", 0.90, "m1", "v1", d1)
        score("saboteur", "judge", 0.80, "m1", "v1", d1)
    for i in range(3):
        span("saboteur", "m1", "v2", d2, duration=300, cost=0.30, repairs=1, run=f"b{i}")
        score("saboteur", "rule", 0.60, "m1", "v2", d2)
        score("saboteur", "judge", 0.95, "m1", "v2", d2)                               # the judge likes the new version: advisory, never a flag
    trace_store.add_event("b0", None, 1, "saboteur", None, "warning", "repaired_output", 1, None)
    for i in range(3):
        span("actuary", "m1", "v1", d1)
        score("actuary", "rule", 0.90, "m1", "v1", d1)
        span("actuary", "m1", "v2", d2)
        score("actuary", "rule", 0.88, "m1", "v2", d2)                                  # a small change: no flag
    score("linker", "fixture", 1.0, "m1", "v1", d1)
    score("linker", "fixture", 0.70, "m1", "v2", d2)                                   # a fixture score that fell
    return d1, d2


def test_per_agent_trends_by_model_and_prompt_version_with_a_flag_for_a_drop(history):
    d1, d2 = history
    out = agent_performance.performance()
    by = {a["agent"]: a for a in out["agents"]}
    sab = by["saboteur"]
    assert [(v["model"], v["prompt_version"], v["scans"]) for v in sab["versions"]] == [("m1", "v1", 3), ("m1", "v2", 3)]
    v1, v2 = sab["versions"]
    assert (v1["rule_score"], v2["rule_score"], v1["judge_score"], v2["judge_score"]) == (0.9, 0.6, 0.8, 0.95)
    assert (v1["duration_ms"], v2["duration_ms"], v2["repair_rate"], v2["warnings"]) == (100.0, 300.0, 1.0, 1)
    assert sab["regression"]["score"] == "rule" and sab["regression"]["drop"] == pytest.approx(0.3) and sab["regression"]["to_version"]["prompt_version"] == "v2"
    assert [(t["day"], t["rule_score"]) for t in sab["trend"]] == [(d1, 0.9), (d2, 0.6)]
    assert by["actuary"]["regression"] is None                                          # 0.02 is below the threshold
    assert by["linker"]["regression"]["score"] == "fixture" and by["linker"]["regression"]["drop"] == pytest.approx(0.3)
    assert out["judge_is_advisory"] is True and out["outcomes"] is None and out["drop_threshold"] == 0.10


def test_the_judge_alone_never_raises_a_flag_and_the_filters_narrow_the_view(app):  # noqa: F811
    score("saboteur", "judge", 0.9, "m1", "v1", "2026-12-01")
    score("saboteur", "judge", 0.2, "m1", "v2", "2026-12-05")
    assert agent_performance.performance(days=730)["agents"][0]["regression"] is None
    score("actuary", "rule", 0.5, "m2", "v1", "2026-12-01")
    assert [a["agent"] for a in agent_performance.performance(agent="actuary", days=730)["agents"]] == ["actuary"]
    assert agent_performance.performance(model="m2", days=730)["agents"][0]["versions"][0]["model"] == "m2"


def test_the_performance_route_is_for_administrators_and_security_engineers_only(history, admin):  # noqa: F811
    assert admin.get("/api/agents/performance").status_code == 200
    body = admin.get("/api/agents/performance?agent=saboteur&days=30").json()
    assert [a["agent"] for a in body["agents"]] == ["saboteur"]
    assert _user(admin, "sec", "security_engineer").get("/api/agents/performance").status_code == 200
    for role in ("developer", "risk_manager", "viewer"):
        assert _user(admin, f"u_{role}", role).get("/api/agents/performance").status_code == 403, role
    assert admin.get("/api/agents/performance?days=0").status_code == 422
