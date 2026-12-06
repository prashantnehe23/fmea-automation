"""B-075: the pull-request fast path and its wall-clock budget."""
from types import SimpleNamespace as NS

import pytest

import core.llm as llm
import workflows.fmea_pipeline as pipeline
from core import budget, crypto_stage, pr_check, providers
from core.scan_scope import classify_tree
from test_finding_lifecycle import failure
from tests.test_b073_record_replay import FakeClient
from tests.test_pr_check import CSRF, PrHarness, SHA, api, make_token, ph  # noqa: F401  (fixtures)

FILES = {
    "src/a.py": "def helper(x):\n    return x + 1\n",
    "src/b.py": "from a import helper\n\ndef use_it():\n    return helper(2)\n",
    "src/c.py": "def alone():\n    return 3\n",
    "src/d.py": "from c import alone\n\ndef use_alone():\n    return alone()\n",
}
IN_A = "src/a.py:2 `return x + 1`"                                   # a line of the changed file
SKIPPED = ("run_controls_assessor", "run_scenario_linkage", "run_root_cause_analyst", "run_sre_agent", "run_validator", "run_llm_judge")


@pytest.fixture
def repo(ph, monkeypatch):
    """A fixture repository: a.py is changed, b.py calls it, c.py and d.py are unrelated to the change."""
    ph.tree = classify_tree([(p, len(t)) for p, t in FILES.items()] + [("README.md", 100)])
    monkeypatch.setattr(pr_check, "fetch_contents", lambda ref, paths: ({p: FILES.get(p, "# readme\n") for p in paths}, {}))
    ph.changes = {"src/a.py": None}
    seen = {"code": None, "calls": {}}
    real = pipeline.run_fmea

    def watching(code, **kw):
        seen["code"], seen["depth"] = code, kw.get("depth")
        return real(code, **kw)
    monkeypatch.setattr(pr_check, "run_fmea", watching)
    for name in SKIPPED:
        inner = getattr(pipeline, name)
        monkeypatch.setattr(pipeline, name, lambda *a, _n=name, _i=inner, **k: seen["calls"].__setitem__(_n, seen["calls"].get(_n, 0) + 1) or _i(*a, **k))
    inner_crypto = crypto_stage.run
    monkeypatch.setattr(crypto_stage, "run", lambda *a, **k: seen["calls"].__setitem__("crypto", seen["calls"].get("crypto", 0) + 1) or inner_crypto(*a, **k))
    ph.seen = seen
    return ph


def test_a_change_to_one_file_examines_that_file_and_its_direct_dependents_only(repo):
    repo.baseline([failure("Existing")])
    out = repo.check([failure("Existing")])
    code = repo.seen["code"]
    assert "src/a.py" in code and "src/b.py" in code                                 # the change and the file that calls it
    assert "src/c.py" not in code and "src/d.py" not in code                          # nothing to do with the change
    assert out["dependents"] == ["src/b.py"] and out["examined"] == 2 and out["depth"] == "fast"


def test_the_fast_path_makes_no_controls_root_cause_sre_or_validator_calls(repo):
    repo.baseline([failure("Existing")])
    repo.seen["calls"].clear()
    repo.check([failure("Existing"), failure("New one", IN_A)])
    assert repo.seen["calls"] == {} and repo.seen["depth"] == "fast"                  # none of the skipped stages (nor the crypto model stage) ran
    repo.check([failure("Existing"), failure("New one", IN_A)], depth="full")
    assert set(repo.seen["calls"]) >= {"run_controls_assessor", "run_root_cause_analyst", "run_sre_agent", "run_validator", "run_llm_judge", "crypto"}


def test_the_comment_states_the_depth_and_what_was_skipped(repo):
    repo.baseline([failure("Existing")])
    repo.scores["New one"] = (9, 6, 6)
    fast = repo.check([failure("Existing"), failure("New one", IN_A)])
    assert "Depth: fast" in fast["comment_markdown"] and "the changed files and 1 direct dependent file(s)" in fast["comment_markdown"]
    for skipped in ("controls", "root cause", "remediation", "validation", "exploit-chain linking"):
        assert skipped in fast["comment_markdown"]
    assert "not validated" in fast["comment_markdown"]
    full = repo.check([failure("Existing"), failure("New one", IN_A)], depth="full")
    assert "Depth: full" in full["comment_markdown"] and "skipped" not in full["comment_markdown"].split("Depth: full")[1]
    assert fast["verdict"] == full["verdict"] == "fail"                                  # the verdict rule is the same at both depths


def test_without_a_diff_the_fast_path_says_it_examined_the_whole_checkout(repo):
    repo.baseline([failure("Existing")])
    repo.changes = {}
    repo.scores["New one"] = (9, 6, 6)
    out = repo.check([failure("Existing"), failure("New one", IN_A)])
    assert "the whole checkout (no diff was available)" in out["comment_markdown"]


def test_a_changed_file_in_a_language_the_index_does_not_read_is_named(repo, monkeypatch):
    files = {**FILES, "src/run.rb": "puts 1\n"}
    repo.tree = classify_tree([(p, len(t)) for p, t in files.items()])
    monkeypatch.setattr(pr_check, "fetch_contents", lambda ref, paths: ({p: files[p] for p in paths}, {}))
    repo.changes = {"src/run.rb": None}
    repo.baseline([failure("Existing")])
    repo.scores["New one"] = (9, 6, 6)
    out = repo.check([failure("Existing"), failure("New one", "src/run.rb:1 `puts 1`")])
    assert out["dependents_unsupported"] == ["src/run.rb"] and "language the index does not read" in out["comment_markdown"]


# ── the time budget ───────────────────────────────────────────────────────────

class Clock:
    """A clock the fake model moves: every model call takes `step` seconds, so no test waits for real time."""
    def __init__(self, step):
        self.now, self.step = 1000.0, step

    def monotonic(self):
        return self.now


@pytest.fixture
def slow_model(monkeypatch):
    clock = Clock(60)
    monkeypatch.setattr(budget, "time", clock)
    client = FakeClient()
    inner = client.chat.completions.create
    def slow(**kw):
        clock.now += clock.step
        return inner(**kw)
    client.chat.completions.create = slow
    monkeypatch.setattr(llm, "_get_client", lambda pid: client)
    monkeypatch.setattr(llm, "get_model_name", lambda: "gpt-5.1")
    return clock, client


def models_calling(ph, names=("run_surveyor", "run_saboteur")):
    """The surveyor and saboteur of the harness really call the (slow) model once each; the actuary does too."""
    from core.models import SystemContext
    def surveyor(code, business_context=""):
        llm.call_llm("survey this")
        return SystemContext(tiering={}, attack_surfaces=[], failure_domains=[])
    saboteur = ph._saboteur
    def saboteur_with_call(code, context, **kw):
        llm.call_llm("brainstorm")
        return saboteur(code, context, **kw)
    score = ph._score
    def scoring(*a, **k):
        llm.call_llm("score")
        return score(*a, **k)
    return surveyor, saboteur_with_call, scoring


def test_with_the_time_budget_reached_the_check_names_what_was_examined_and_what_was_not(repo, slow_model, monkeypatch):
    repo.baseline([failure("Existing")])
    surveyor, saboteur, scoring = models_calling(repo)
    monkeypatch.setattr(pipeline, "run_surveyor", surveyor)
    monkeypatch.setattr(pipeline, "run_saboteur", saboteur)
    monkeypatch.setattr(pipeline, "score_all_failures", scoring)
    repo.next_failures = [failure("Existing"), failure("Found late", IN_A)]
    out = pr_check.run_pr_check("acme", "shop", SHA, 7, time_budget_s=100)
    # surveyor ends at 60 s, the saboteur starts at 60 and ends at 120 s, the scoring call would start after the deadline
    assert out["budget_reached"] is True and out["time_reached"] is True and out["verdict"] == "pass"
    assert "Time budget reached (100 s)" in out["summary"]
    assert out["model_pass_unfinished"] == ["src/a.py", "src/b.py"]                    # what the model pass did not finish
    assert "Found late" in out["found_not_used"] or "Existing" in out["found_not_used"]
    assert out["new"] == [] and "Not examined by the model pass" in out["comment_markdown"] and "`src/a.py`, `src/b.py`" in out["comment_markdown"]
    assert "passes without a verdict on the code" in out["comment_markdown"]
    assert slow_model[1].calls == 2                                                      # no model call started after the deadline


def test_a_deterministic_finding_still_fails_the_check_when_the_time_budget_is_reached(repo, slow_model, monkeypatch):
    repo.baseline([failure("Existing")])
    surveyor, saboteur, scoring = models_calling(repo)
    monkeypatch.setattr(pipeline, "run_surveyor", surveyor)
    monkeypatch.setattr(pipeline, "run_saboteur", saboteur)
    monkeypatch.setattr(pipeline, "score_all_failures", scoring)
    FILES_BAD = {**FILES, "src/a.py": "import hashlib\n\ndef helper(x):\n    return hashlib.md5(x).hexdigest()\n"}
    monkeypatch.setattr(pr_check, "fetch_contents", lambda ref, paths: ({p: FILES_BAD.get(p, "# readme\n") for p in paths}, {}))
    repo.next_failures = [failure("Existing")]
    out = pr_check.run_pr_check("acme", "shop", SHA, 7, time_budget_s=100)
    assert out["time_reached"] is True
    assert out["verdict"] == "fail" and any(i.get("rule") for i in out["new"])           # a rule needs no model, so the clock cannot lose it
    assert "time budget of 100 seconds" in out["comment_markdown"] and "Not examined by the model pass" in out["comment_markdown"]


def test_a_request_can_lower_the_projects_time_budget_but_never_raise_it(repo, slow_model, monkeypatch):
    from memory import db
    db.set_pr_check_config(repo.project["id"], time_budget_s=100)
    seen = []
    real = budget.spend_limit
    monkeypatch.setattr(pr_check.budget, "spend_limit", lambda usd, seconds=None: seen.append(seconds) or real(usd, seconds))
    repo.baseline([failure("A")])
    repo.next_failures = [failure("A")]
    pr_check.run_pr_check("acme", "shop", SHA, 7, time_budget_s=40)
    pr_check.run_pr_check("acme", "shop", SHA, 7, time_budget_s=900)
    pr_check.run_pr_check("acme", "shop", SHA, 7)
    assert seen == [40, 100, 100]


def test_the_route_takes_a_depth_and_a_time_budget_and_the_config_route_keeps_the_time_budget(repo, api, monkeypatch):
    from api.main import app
    from fastapi.testclient import TestClient
    got = {}
    monkeypatch.setattr("api.routers.ci.run_pr_check", lambda *a, **k: got.update(args=a) or {"verdict": "pass", "cost_usd": 0.0})
    token = make_token(api)
    ci = TestClient(app)
    ci.post("/api/pr-check", json={"repo": "acme/shop", "head_sha": SHA, "time_budget_s": 60, "depth": "full"}, headers={"Authorization": f"Bearer {token}"})
    assert got["args"][5:] == (60, "full")
    ci.post("/api/pr-check", json={"repo": "acme/shop", "head_sha": SHA}, headers={"Authorization": f"Bearer {token}"})
    assert got["args"][5:] == (None, "fast")                                              # fast is the default depth
    assert ci.post("/api/pr-check", json={"repo": "acme/shop", "head_sha": SHA, "depth": "deep"}, headers={"Authorization": f"Bearer {token}"}).status_code == 422
    pid = repo.project["id"]
    assert api.put(f"/api/projects/{pid}/pr-check", json={"time_budget_s": 120}).json()["time_budget_s"] == 120
    assert api.get(f"/api/projects/{pid}/pr-check").json()["time_budget_s"] == 120
    assert api.put(f"/api/projects/{pid}/pr-check", json={"time_budget_s": 5}).status_code == 422


def test_the_deadline_stops_new_calls_only_and_a_spend_stop_still_says_money(repo, slow_model, monkeypatch):
    clock, client = slow_model
    tracker_seen = {}
    with budget.spend_limit(1.0, seconds=100) as tracker:
        llm.call_llm("one")                                                               # t = 60: allowed
        llm.call_llm("two")                                                               # starts at 60 < 100: allowed, ends at 120
        with pytest.raises(budget.BudgetReached) as stop:
            llm.call_llm("three")                                                         # would start after the deadline
        tracker_seen["timed_out"] = tracker.timed_out
    assert "time budget of 100 seconds" in str(stop.value) and tracker_seen["timed_out"] and client.calls == 2
    with budget.spend_limit(0.000001) as money:
        with pytest.raises(budget.BudgetReached) as spent:
            llm.call_llm("four")
    assert "spend limit" in str(spent.value) and money.timed_out is False
