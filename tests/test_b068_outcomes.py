"""B-068 (ADR-046): outcome events from human decisions, the dismissed state, and the acceptance metrics."""
import json

import pytest
from fastapi.testclient import TestClient

import memory.db as db
import workflows.fmea_pipeline as pipeline
from core import outcomes
from memory import outcome_store, scan_jobs as jobs
from test_finding_lifecycle import WS, Harness, failure
from tests.test_fix_review import _body, client, stored  # noqa: F401  (fixtures)
from tests.test_auth import _user, admin, app  # noqa: F401  (fixtures)

CSRF = {"X-Requested-With": "fmea"}


@pytest.fixture(autouse=True)
def own_database(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "own.db")


@pytest.fixture
def h(monkeypatch, tmp_path):
    import core.settings as settings
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    return Harness(monkeypatch, tmp_path)


def all_events(workspace_id=None):
    return outcome_store.events(workspace_id, 365)


def one_finding(h):
    result = h.scan([failure("Finding A")])
    return result["workspace_id"], result["failures"][0].finding_id


# ── one event per decision, with the actor ────────────────────────────────────

def test_confirm_fixed_still_present_accepted_dismissed_and_reopened_each_produce_one_event_with_the_actor(h):
    ws, fid = one_finding(h)
    for state, actor, signal, polarity in (("fixed", "dana", "fixed_by_person", "positive"), ("confirmed", "dana", "confirmed_real", "positive"),
                                           ("accepted", "eve", "risk_accepted", "positive"), ("dismissed", "eve", "dismissed_not_real", "negative"),
                                           ("confirmed", "dana", "confirmed_real", "positive")):          # the last one reopens a dismissed finding
        before = len(all_events(ws))
        assert db.set_scenario_state(ws, fid, state, actor=actor, note="set by a person")
        new = all_events(ws)[before:]
        assert len(new) == 1
        assert (new[0]["signal"], new[0]["polarity"], new[0]["source"], new[0]["actor"], new[0]["finding_id"]) == (signal, polarity, "human", actor, fid)
        assert new[0]["agent"] == "saboteur" and new[0]["model"] and new[0]["prompt_version"]      # attributed to the stage that produced it (ADR-045 trace)


def test_the_scans_own_moves_are_stored_as_automated_signals_and_never_counted(h):
    ws, fid = one_finding(h)
    h.scan([])                                                                    # not reproduced: a fix candidate
    h.scan([failure("Finding A")])                                                # reappeared
    signals = [(e["signal"], e["source"], e["actor"]) for e in all_events(ws)]
    assert ("not_reproduced", "automated", None) in signals and ("reappeared", "automated", None) in signals
    assert outcomes.metrics(all_events(ws))["triage"] == {"accepted": 0, "decided": 0, "rate": None, "too_few": True}


def test_an_adjustment_is_a_score_signal_against_the_score_the_actuary_gave(h):
    ws, fid = one_finding(h)                                                      # the harness actuary gave 8 / 5 / 5
    for (s, o, d), signal in (((8, 5, 5), "score_kept"), ((9, 6, 6), "score_raised"), ((6, 4, 4), "score_lowered")):
        db.save_adjustment(ws, "Finding A", s, o, d, "a person's reasoning here", adjusted_by="dana", finding_id=fid)
        e = all_events(ws)[-1]
        assert (e["signal"], e["actor"], e["agent"]) == (signal, "dana", "actuary")
        assert (e["detail"]["from_severity"], e["detail"]["from_occurrence"], e["detail"]["from_detection"], e["detail"]["rpn"]) == (8, 5, 5, s * o * d)


def test_a_fix_decision_is_an_event_of_the_remediation_agent_with_the_person(client, stored):
    for decision, signal, polarity in (("accepted", "fix_accepted", "positive"), ("edited", "fix_edited", "positive"), ("rejected", "fix_rejected", "negative")):
        edits = [] if decision == "rejected" else [{"file": "public.py", "start_line": 9, "end_line": 9, "replacement": "    r = None"}]
        assert client.post("/api/remediate/decision", json={**_body(stored), "decision": decision, "edits": edits}).status_code == 200
        e = all_events(stored.workspace_id)[-1]
        assert (e["signal"], e["polarity"], e["agent"], e["finding_id"], e["scan_id"]) == (signal, polarity, "sre", stored.finding_id, 77) and e["actor"]
    assert len(all_events(stored.workspace_id)) == 3                                # one per decision


def test_a_chat_proposal_applied_or_dismissed_is_an_event_and_a_failed_apply_takes_its_event_back(h):
    ws, fid = one_finding(h)
    thread = db.get_or_create_chat_thread(ws)
    applied = db.create_proposal(thread["id"], None, "score_adjustment", "Finding A", {}, "reason", finding_id=fid)
    dismissed = db.create_proposal(thread["id"], None, "score_adjustment", "Finding A", {}, "reason", finding_id=fid)
    assert db.decide_proposal(applied, "applied", decided_by="dana") and db.decide_proposal(dismissed, "dismissed", decided_by="eve")
    events = [e for e in all_events(ws) if e["signal"].startswith("proposal_")]
    assert [(e["signal"], e["actor"], e["agent"], e["detail"]["proposal_id"]) for e in events] == [("proposal_applied", "dana", "chat", applied), ("proposal_dismissed", "eve", "chat", dismissed)]
    assert db.decide_proposal(applied, "applied", decided_by="dana") is False and len([e for e in all_events(ws) if e["signal"].startswith("proposal_")]) == 2
    db.reopen_proposal(applied)                                                      # applying failed: the claim is undone, so is its event
    assert [e["signal"] for e in all_events(ws) if e["signal"].startswith("proposal_")] == ["proposal_dismissed"]


# ── the metrics, against a hand count ─────────────────────────────────────────

def event(ws, finding, signal, **detail):
    polarity, source = outcomes.SIGNALS[signal]
    with db._lock:
        conn = db.get_db()
        try:
            outcome_store.insert(conn, ws, finding, signal, polarity, source, "dana", outcomes.detail(**detail), agent="saboteur", model="m1", prompt_version="v1")
            conn.commit()
        finally:
            conn.close()


def test_the_projects_acceptance_matches_a_hand_count_with_the_latest_decision_per_finding():
    ws = 1
    # eight findings decided: 2 confirmed, 2 accepted, 1 fixed, 2 dismissed, and one that was dismissed and then reopened (counts once, as accepted)
    for i, signal in enumerate(["confirmed_real", "confirmed_real", "risk_accepted", "risk_accepted", "fixed_by_person", "dismissed_not_real", "dismissed_not_real"]):
        event(ws, f"f_{i:016x}", signal)
    event(ws, f"f_{7:016x}", "dismissed_not_real")
    event(ws, f"f_{7:016x}", "confirmed_real")                                         # a changed mind: the later decision counts, once
    event(ws, f"f_{8:016x}", "not_reproduced")                                          # automated: not a decision
    m = outcomes.metrics([e for e in all_events(ws) if e["source"] == "human"])
    assert m["triage"] == {"accepted": 6, "decided": 8, "rate": 0.75, "too_few": False}      # by hand: 6 of the 8 findings are accepted as real
    # four fix decisions: accepted, edited, edited, rejected -> 3 of 4; only four decided: too few for a rate
    for signal in ("fix_accepted", "fix_edited", "fix_edited", "fix_rejected"):
        event(ws, "f_00000000000000aa", signal)
    fix = outcomes.metrics([e for e in all_events(ws) if e["source"] == "human"])["fix"]
    assert fix == {"accepted": 3, "decided": 4, "rate": None, "too_few": True}
    event(ws, "f_00000000000000aa", "fix_rejected")
    assert outcomes.metrics([e for e in all_events(ws) if e["source"] == "human"])["fix"]["rate"] == 0.6          # 3 of 5
    # score agreement: kept, lowered by one step, lowered by two steps (disagrees), raised (disagrees)
    event(ws, f"f_{20:016x}", "score_kept", severity=8, occurrence=5, detection=5, from_severity=8, from_occurrence=5, from_detection=5)
    event(ws, f"f_{21:016x}", "score_lowered", severity=7, occurrence=5, detection=5, from_severity=8, from_occurrence=5, from_detection=5)
    event(ws, f"f_{22:016x}", "score_lowered", severity=6, occurrence=5, detection=5, from_severity=8, from_occurrence=5, from_detection=5)
    event(ws, f"f_{23:016x}", "score_raised", severity=9, occurrence=5, detection=5, from_severity=8, from_occurrence=5, from_detection=5)
    agree = outcomes.metrics([e for e in all_events(ws) if e["source"] == "human"])["score_agreement"]
    assert (agree["accepted"], agree["decided"], agree["rate"], agree["too_few"]) == (2, 4, None, True)


def test_below_five_decided_findings_there_is_no_percentage():
    for i in range(4):
        event(1, f"f_{i:016x}", "confirmed_real")
    assert outcomes.metrics(all_events(1))["triage"] == {"accepted": 4, "decided": 4, "rate": None, "too_few": True}
    event(1, f"f_{4:016x}", "dismissed_not_real")
    assert outcomes.metrics(all_events(1))["triage"]["rate"] == 0.8


def test_the_window_is_ninety_days_and_the_per_agent_view_groups_by_agent_model_and_version():
    event(1, f"f_{0:016x}", "confirmed_real")
    with db._lock:
        conn = db.get_db()
        conn.execute("INSERT INTO outcome_events (workspace_id, finding_id, signal, polarity, source, actor, agent, model, prompt_version, confidence, detail, at)"
                     " VALUES (1, ?, 'dismissed_not_real', 'negative', 'human', 'dana', 'saboteur', 'm2', 'v2', 1.0, '{}', '2020-01-01T00:00:00')", (f"f_{1:016x}",))
        conn.commit(); conn.close()
    assert [e["finding_id"] for e in outcome_store.events(1, 90)] == [f"f_{0:016x}"]
    rows = outcomes.by_agent(outcome_store.events(None, 3650))
    assert [(r["agent"], r["model"], r["prompt_version"], r["triage"]["decided"]) for r in rows] == [("saboteur", "m1", "v1", 1), ("saboteur", "m2", "v2", 1)]


# ── dismissed ─────────────────────────────────────────────────────────────────

def test_a_dismissed_finding_stays_dismissed_whether_a_scan_reports_it_or_not_and_the_saboteur_is_not_asked_for_it(h):
    ws, fid = one_finding(h)
    assert db.set_scenario_state(ws, fid, "dismissed", actor="dana")
    h.saboteur_calls.clear()
    h.scan([failure("Finding A"), failure("Finding B")])
    assert {r["failure_mode"]: r["state"] for r in db.get_locked_scenarios(ws)}["Finding A"] == "dismissed"          # reported again: unchanged
    assert "Finding A" not in (h.saboteur_calls[0]["locked_names"] or []) and "Finding A" not in (h.saboteur_calls[0].get("previous_names") or [])
    h.scan([failure("Finding B")])
    assert {r["failure_mode"]: r["state"] for r in db.get_locked_scenarios(ws)}["Finding A"] == "dismissed"          # not reported: not a fix candidate
    assert not any(e["signal"] in ("not_reproduced", "reappeared") and e["finding_id"] == fid for e in all_events(ws))


def test_the_pull_request_check_treats_a_dismissed_finding_as_known(monkeypatch, tmp_path):
    from tests.test_pr_check import PrHarness, EVIDENCE
    import core.settings as settings
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    ph = PrHarness(monkeypatch, tmp_path)
    ph.scores["Dismissed one"] = (9, 6, 6)
    ws = ph.baseline([failure("Dismissed one", EVIDENCE)])
    fid = db.get_locked_scenarios(ws)[0]["finding_id"]
    db.set_scenario_state(ws, fid, "dismissed", actor="dana")
    out = ph.check([failure("Dismissed one", EVIDENCE)])
    assert out["new"] == [] and out["regressed"] == [] and out["verdict"] == "pass"


def test_a_person_dismisses_and_reopens_through_the_state_route_and_cannot_dismiss_twice(h, admin):  # noqa: F811
    ws, fid = one_finding(h)
    r = admin.post(f"/api/workspace/{ws}/findings/state", json={"finding_id": fid, "state": "dismissed"})
    assert r.status_code == 200 and r.json()["state"] == "dismissed"
    assert admin.post(f"/api/workspace/{ws}/findings/state", json={"finding_id": fid, "state": "dismissed"}).status_code == 409
    assert admin.post(f"/api/workspace/{ws}/findings/state", json={"finding_id": fid, "state": "confirmed"}).status_code == 200
    assert [e["signal"] for e in all_events(ws)[-2:]] == ["dismissed_not_real", "confirmed_real"]
    assert all(e["actor"] == "root" for e in all_events(ws)[-2:])


# ── routes, levels, deletion, history ─────────────────────────────────────────

def test_the_routes_show_the_project_to_its_members_and_the_agents_to_security_roles_and_never_a_person(h, admin):  # noqa: F811
    from tests.test_b067_ops_and_agent_view import SECRET  # noqa: F401
    portfolio = admin.post("/api/portfolios", json={"name": "Shop"}).json()
    pid = admin.post(f"/api/portfolios/{portfolio['id']}/projects", json={"name": "api", "repo_url": "https://github.com/shop/api"}).json()["id"]
    ws = db.upsert_workspace(WS)
    for i in range(5):
        event(ws, f"f_{i:016x}", "confirmed_real")
    body = admin.get(f"/api/projects/{pid}/outcomes").json()
    assert body["triage"]["decided"] == 5 and body["triage"]["rate"] == 1.0 and body["min_decided"] == 5
    agents = admin.get("/api/outcomes/by-agent").json()["agents"]
    assert agents[0]["agent"] == "saboteur" and agents[0]["triage"]["decided"] == 5
    assert "dana" not in json.dumps([body, agents])                                     # acceptance is never shown by person
    assert _user(admin, "sec", "security_engineer").get("/api/outcomes/by-agent").status_code == 200
    for role in ("developer", "risk_manager", "viewer"):
        assert _user(admin, f"u_{role}", role).get("/api/outcomes/by-agent").status_code == 403, role


def test_outcomes_are_deleted_with_their_project_and_nothing_is_backfilled(h):
    ws, fid = one_finding(h)
    with db._lock:                                                                     # a decision recorded the old way, before outcomes existed
        conn = db.get_db()
        conn.execute("INSERT INTO finding_events (workspace_id, failure_mode, from_state, to_state, actor, at, finding_id) VALUES (?, 'x', 'confirmed', 'fixed', 'dana', '2026-01-01', ?)", (ws, fid))
        conn.commit(); conn.close()
    assert all_events(ws) == []                                                         # counting starts the day it ships
    db.set_scenario_state(ws, fid, "fixed", actor="dana")
    doomed = db.create_project(db.create_portfolio("Doomed")["id"], "api", "https://github.com/acme/doomed")
    doomed_ws = db.upsert_workspace(type("W", (), {"customer": "Doomed", "project": "api", "function": "", "business_tier": "Tier 1", "user_type": "b2b",
                                                  "business_context": "", "customer_learning": True})())
    event(doomed_ws, f"f_{9:016x}", "confirmed_real")
    assert all_events(doomed_ws)
    db.delete_project(doomed["id"])
    assert all_events(doomed_ws) == [] and len(all_events(ws)) == 1                    # only that project's outcomes went
