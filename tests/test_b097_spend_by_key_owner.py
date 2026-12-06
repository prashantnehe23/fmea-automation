"""B-097 (ADR-044): spend limits by key owner, prediction and confirmation, warnings, continuing a budget-stopped scan."""
import json
import threading

import pytest
from fastapi.testclient import TestClient

import core.settings as settings
import memory.db as db
import workflows.fmea_pipeline as pipeline
from core import budget, parallel, predict, scan_jobs
from memory import scan_jobs as store
from test_finding_lifecycle import failure
from tests.test_auth import CSRF, PASSWORD, _user, admin, app  # noqa: F401  (fixtures)
from tests.test_b071_checkpoints import CODES, PER_BATCH, Rig, job, rig, wait_done  # noqa: F401  (fixtures)


@pytest.fixture(autouse=True)
def mode(monkeypatch):
    for k in ("FMEA_KEY_OWNER", "FMEA_PLATFORM_CEILING_SCAN_USD", "FMEA_PLATFORM_CEILING_REQUEST_USD", "FMEA_PLATFORM_CEILING_DAY_USD"):
        monkeypatch.delenv(k, raising=False)


# ── who may change a ceiling ──────────────────────────────────────────────────

def test_with_the_platform_key_a_ceiling_cannot_be_raised_above_the_hard_default(app, admin, monkeypatch):  # noqa: F811
    monkeypatch.setenv("FMEA_KEY_OWNER", "platform")
    state = admin.get("/api/settings/spend").json()
    assert state["key_owner"] == "platform" and state["hard"] == {"scan": 2.0, "request": 0.5, "day": 10.0}
    assert state["scan_usd"] == 2.0                                          # the stored 5.00 is capped by the platform limit
    for field, too_much in (("scan_usd", 2.5), ("request_usd", 1.0), ("day_usd", 11)):
        r = admin.patch("/api/settings/spend", json={field: too_much})
        assert r.status_code == 422 and "cannot be above" in r.json()["detail"], field
    assert admin.patch("/api/settings/spend", json={"scan_usd": 1.5}).json()["scan_usd"] == 1.5        # lowering is allowed
    settings.set_setting("spend_ceiling_scan_usd", 99.0)                     # even a value stored some other way cannot lift it
    assert budget.default_ceiling("scan") == 2.0 and budget.default_ceiling("scan", 50.0) == 2.0
    monkeypatch.setenv("FMEA_PLATFORM_CEILING_SCAN_USD", "3")                # the operator moves the hard value without a release
    assert budget.default_ceiling("scan") == 3.0


def test_with_the_customers_key_an_administrator_sets_the_ceilings_and_they_apply(app, admin):  # noqa: F811
    dev = _user(admin, "dana", "developer")
    state = admin.get("/api/settings/spend").json()
    assert state["key_owner"] == "customer" and state["hard"] == {"scan": None, "request": None, "day": None}
    assert dev.patch("/api/settings/spend", json={"scan_usd": 50}).status_code == 403
    r = admin.patch("/api/settings/spend", json={"scan_usd": 40, "day_usd": 400})
    assert r.status_code == 200 and (budget.default_ceiling("scan"), budget.effective_limit("day")) == (40.0, 400.0)


# ── prediction and confirmation ───────────────────────────────────────────────

def started_scan(client, **extra):
    r = client.post("/api/scan", json={"code": "print('x')", **extra})
    return r


@pytest.fixture
def scans(monkeypatch, admin):  # noqa: F811
    ran = []
    monkeypatch.setattr("api.routers.scan.run_fmea", lambda code, **kw: ran.append(code) or {"failures": [], "risks": [], "workspace_id": None})
    return admin, ran


def test_the_platform_key_shows_the_prediction_and_starts_only_after_the_person_confirms(scans, monkeypatch):
    client, ran = scans
    monkeypatch.setenv("FMEA_KEY_OWNER", "platform")
    shown = client.post("/api/scan/estimate", json={"code": "print('x')"}).json()
    assert shown["confirmation_required"] is True and shown["usd"] > 0 and shown["raw_usd"] > 0 and shown["ceiling_usd"] == 2.0
    refused = started_scan(client)
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "estimate_confirmation_required"
    assert refused.json()["detail"]["estimate"]["usd"] == shown["usd"] and ran == []              # nothing started, nothing spent
    assert started_scan(client, confirmed_estimate_usd=shown["usd"] * 3).status_code == 409        # not the figure the person saw
    ok = started_scan(client, confirmed_estimate_usd=shown["usd"])
    assert ok.status_code == 200 and ran == ["print('x')"]


def test_with_the_customers_key_it_is_confirmed_only_when_above_half_the_scan_ceiling(scans):
    client, ran = scans
    settings.set_setting("spend_ceiling_scan_usd", 5.0)
    assert client.post("/api/scan/estimate", json={"code": "print('x')"}).json()["confirmation_required"] is False
    assert started_scan(client).status_code == 200                                                # small scan: no confirmation
    settings.set_setting("spend_ceiling_scan_usd", 0.0001)                                        # now the estimate is over half of it
    assert started_scan(client).status_code == 409 and len(ran) == 1


def test_the_estimate_is_calibrated_by_the_projects_last_five_scans_and_shows_both_figures(app):  # noqa: F811
    ws = db.upsert_workspace(type("W", (), {"customer": "C", "project": "P", "function": "", "business_tier": "Tier 1",
                                           "user_type": "b2b", "business_context": "", "customer_learning": True})())
    raw = predict.predict([4000], ws)
    assert raw["calibration"] == 1.0 and raw["usd"] == raw["raw_usd"]
    for actual in (0.2, 0.4, 0.6):                                                                # three scans cost half to 1.5 of their estimate
        job_id = store.create("scan", ws, None)
        store.set_estimate(job_id, 0.4)
        store.finish(job_id, "completed", result={}, cost_usd=actual)
    calibrated = predict.predict([4000], ws)
    assert calibrated["calibration"] == 1.0 and calibrated["raw_usd"] == raw["raw_usd"]            # median of 0.5, 1.0, 1.5
    job_id = store.create("scan", ws, None); store.set_estimate(job_id, 0.4); store.finish(job_id, "completed", result={}, cost_usd=0.8)
    assert predict.predict([4000], ws)["calibration"] == 1.25 and predict.predict([4000], ws)["usd"] == pytest.approx(raw["raw_usd"] * 1.25)


# ── warnings ──────────────────────────────────────────────────────────────────

def test_warnings_are_emitted_once_each_at_70_80_and_90_percent_with_parallel_batches(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "s.json")
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "8")
    scan_jobs.reset_for_tests()

    def body(job_id, on_progress):
        def work():
            return parallel.ordered_map(lambda i: budget.record("gpt-5.1", 96_000, 0), range(9))        # 9 x $0.12 against $1.00
        try:
            budget.run_scan(1.0, None, work)
        except budget.BudgetReached:
            pass
        return {"ok": True}, None

    handle = scan_jobs.submit("scan", body)
    handle.future.result(timeout=10)
    events = [e for e, p in [(p, None) for p in scan_jobs._brokers[handle.job_id].since(0) and [x[1] for x in scan_jobs._brokers[handle.job_id].since(0)]]]
    warned = [e["percent"] for e in events if e.get("stage") == "budget_warning"]
    assert sorted(warned) == [70, 80, 90]                                                            # each exactly once
    stored = store.get(handle.job_id)["budget_warnings"]
    assert sorted(w["percent"] for w in stored) == [70, 80, 90] and all(w["limit_usd"] == 1.0 for w in stored)
    assert scan_jobs.view(handle.job_id)["budget_warnings"] == stored                                # a later reader sees them too
    scan_jobs.reset_for_tests()


# ── usage ─────────────────────────────────────────────────────────────────────

def test_the_usage_route_reports_day_spend_and_the_running_scan_against_their_ceilings(app, admin):  # noqa: F811
    portfolio = admin.post("/api/portfolios", json={"name": "Shop"}).json()
    pid = admin.post(f"/api/portfolios/{portfolio['id']}/projects", json={"name": "api", "repo_url": "https://github.com/shop/api"}).json()["id"]
    ws = db.upsert_workspace(type("W", (), {"customer": "Shop", "project": "api", "function": "", "business_tier": "Tier 1",
                                           "user_type": "b2b", "business_context": "", "customer_learning": True})())
    from memory import spend_log
    spend_log.add_spend(ws, 7.5)
    settings.set_setting("spend_ceiling_day_usd", 10.0)
    running = store.create("scan", ws, None)
    store.mark_started(running)
    store.set_stage(running, "saboteur", [], 4.0, None)
    settings.set_setting("spend_ceiling_scan_usd", 5.0)
    usage = admin.get(f"/api/projects/{pid}/usage").json()
    assert usage["day"] == {"spent_usd": 7.5, "ceiling_usd": 10.0, "percent": 75.0} and usage["warn_at"] == [70, 80, 90]
    assert usage["running"]["percent"] == 80.0 and usage["running"]["job_id"] == running and usage["key_owner"] == "customer"


# ── continuing a budget-stopped scan ──────────────────────────────────────────

def stopped_scan(rig_):
    """A scan the spend ceiling stopped in the saboteur: the first two batches finished."""
    real = pipeline.run_saboteur
    state = {"once": True}
    def stops(*a, **k):
        if state["once"] and k.get("part") == (3, 3):
            state["once"] = False
            raise budget.BudgetReached("The spend limit of $5.00 was reached.")
        return real(*a, **k)
    rig_.monkeypatch.setattr(pipeline, "run_saboteur", stops)
    return rig_.start()


def test_a_budget_stopped_scan_continues_on_the_same_job_without_repeating_finished_units(rig):
    uninterrupted = rig.start(workspace=None)
    first = stopped_scan(rig)
    assert job(first)["state"] == "completed" and job(first)["budget_reached"] and scan_jobs.view(first)["continuable"] is True
    assert store.checkpoint_stages(first)                                                            # the units are kept
    rig.reset_calls()
    rig.wait(scan_jobs.resume(first, rig.make_body(), continuing=True))
    done = job(first)
    assert done["state"] == "completed" and not done["budget_reached"] and done["attempt"] == 2
    assert rig.calls()["surveyor"] == 0 and rig.calls()["saboteur"] == 1                              # only the batch that had not finished
    import re
    seen = lambda r, key, field: re.findall(field + r"=(?:'([^']*)'|(\d+))", " ".join(r[key]))                  # noqa: E731  (the stored result is text)
    for key, field in (("failures", "failure_mode"), ("risks", "failure_mode"), ("risks", "rpn"), ("validations", "failure_mode")):
        assert seen(done["result"], key, field) == seen(job(uninterrupted)["result"], key, field) != [], (key, field)
    assert store.checkpoint_stages(first) == [] and scan_jobs.view(first)["continuable"] is False    # finished: units removed


def test_continuing_counts_what_was_spent_so_a_platform_key_cannot_pass_the_hard_limit(rig, monkeypatch):
    from api.main import app as application
    client = TestClient(application, headers=CSRF)
    first = stopped_scan(rig)
    store.set_stage(first, "saboteur", ["surveyor"], 2.0, None)                                       # it spent the whole platform limit
    monkeypatch.setenv("FMEA_KEY_OWNER", "platform")
    refused = client.post(f"/api/scans/{first}/continue")
    assert refused.status_code == 409 and "platform" in refused.json()["detail"]
    store.set_stage(first, "saboteur", ["surveyor"], 0.5, None)                                       # a scan the person limited to less
    seen = {}
    real = budget.run_scan
    monkeypatch.setattr("api.scan_body.budget.run_scan", lambda requested, *a, **k: seen.update(limit=requested) or real(requested, *a, **k))
    ok = client.post(f"/api/scans/{first}/continue")
    wait_done(first)
    assert ok.status_code == 200 and seen["limit"] == pytest.approx(1.5)                              # hard 2.00 minus 0.50 already spent


def test_with_the_customers_key_the_scan_continues_after_the_ceiling_is_raised(rig, monkeypatch):
    from api.main import app as application
    client = TestClient(application, headers=CSRF)
    first = stopped_scan(rig)
    settings.set_setting("spend_ceiling_scan_usd", 5.0)
    store.set_stage(first, "saboteur", ["surveyor"], 5.0, None)
    refused = client.post(f"/api/scans/{first}/continue")
    assert refused.status_code == 409 and "administrator" in refused.json()["detail"]
    settings.set_setting("spend_ceiling_scan_usd", 8.0)                                               # an administrator raises it
    assert client.post(f"/api/scans/{first}/continue").status_code == 200
    wait_done(first)
    assert job(first)["state"] == "completed" and not job(first)["budget_reached"] and job(first)["cost_usd"] >= 5.0
    assert client.post(f"/api/scans/{first}/continue").status_code == 409                              # nothing left to continue
