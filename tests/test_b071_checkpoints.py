"""B-071 (ADR-043): stage checkpoints and resume of a failed or cancelled scan job."""
import json

import pytest

import core.settings as settings
import memory.db as db
import workflows.fmea_pipeline as pipeline
from core import checkpoints, job_context, scan_jobs
from core.partial_result import STAGES
from memory import scan_jobs as store
from test_finding_lifecycle import WS, failure
from tests.test_discovery_phase0 import BatchHarness

CODES = ["# ── a.py ──\nbatch one", "# ── b.py ──\nbatch two", "# ── c.py ──\nbatch three"]
PER_BATCH = [[failure("F1"), failure("Shared")], [failure("shared"), failure("F2")], [failure("F3")]]


@pytest.fixture
def rig(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    monkeypatch.setenv("FMEA_BATCH_CONCURRENCY", "1")            # batches one after the other: which one fails is exact
    monkeypatch.setenv("FMEA_SCAN_WORKERS", "1")
    scan_jobs.reset_for_tests()
    bh = BatchHarness(monkeypatch, tmp_path)
    bh.per_batch, bh.codes = PER_BATCH, [pipeline.number_lines(c) for c in CODES]
    r = Rig(bh, monkeypatch)
    yield r
    scan_jobs.reset_for_tests()


class Rig:
    def __init__(self, bh, monkeypatch):
        self.bh, self.monkeypatch = bh, monkeypatch
        self.fail = None                                      # (stage, key) that raises once
        for name, stage in (("run_saboteur", "saboteur"), ("run_validator", "validator"), ("run_sre_agent", "sre")):
            real = getattr(pipeline, name)
            self._wrap(name, real, stage)

    def _wrap(self, name, real, stage):
        def wrapped(*a, **k):
            if self.fail and self.fail[0] == stage and self.fail[1](a, k):
                self.fail = None
                raise RuntimeError(f"{stage} broke")
            return real(*a, **k)
        self.monkeypatch.setattr(pipeline, name, wrapped)

    def make_body(self, code=None, scope=None, workspace=WS):
        def make(kind, source, spec):
            def body(job_id, on_progress):
                return pipeline.run_fmea(code or source, workspace=workspace, force_rerun=True, batches=spec["batches"], scope=scope,
                                         on_progress=on_progress), None
            return body
        return make

    def start(self, workspace=WS, **kw):
        spec = {"batches": CODES, "max_spend_usd": None, "max_failure_modes": None, "force_rerun": True, "discovery": "scenarios",
                "workspace": vars(workspace) if workspace else None, "scope": None, "known_paths": [], "repo": {}}
        ws_id = db.upsert_workspace(workspace) if workspace else None
        source = "\n\n".join(CODES)
        handle = scan_jobs.submit("github_scan", self.make_body(workspace=workspace, **kw)("github_scan", source, spec), workspace_id=ws_id,
                                  source=source, workspace=vars(workspace) if workspace else None, spec=spec)
        return self.wait(handle)

    def resume(self, job_id, **kw):
        return self.wait(scan_jobs.resume(job_id, self.make_body(**kw)))

    @staticmethod
    def wait(handle):
        try:
            handle.future.result(timeout=20)
        except BaseException:
            pass
        return handle.job_id

    def calls(self):
        return {k: len(v) for k, v in self.bh.calls.items()}

    def reset_calls(self):
        for v in self.bh.calls.values():
            v.clear()


def job(job_id):
    return store.get(job_id)


def count(sql):
    return db.get_db().execute(sql).fetchone()[0]


# ── criteria ──────────────────────────────────────────────────────────────────

def test_a_scan_failed_during_the_saboteur_resumes_without_calling_the_surveyor_again(rig):
    rig.fail = ("saboteur", lambda a, k: k.get("part") == (3, 3))
    first = rig.start()
    assert job(first)["state"] == "failed" and job(first)["error_stage"] == "saboteur"
    assert scan_jobs.view(first)["resumable"] is True
    assert rig.calls()["surveyor"] == 3 and rig.calls()["saboteur"] == 2          # batches one and two finished, the third broke
    rig.reset_calls()
    assert rig.resume(first) == first
    assert job(first)["state"] == "completed"
    calls = rig.calls()
    assert calls["surveyor"] == 0                                       # the three finished batches are not called again
    assert calls["saboteur"] == 1 and rig.bh.saboteur_calls[-1]["part"] == (3, 3)      # only the batch that had not finished
    assert job(first)["attempt"] == 2 and job(first)["resumed_from_stage"] == "saboteur"


def test_a_resumed_scan_gives_the_findings_of_an_uninterrupted_run(rig):
    uninterrupted = rig.start(workspace=None)
    rig.fail = ("validator", lambda a, k: True)
    broken = rig.start(workspace=None)
    assert job(broken)["state"] == "failed"
    rig.resume(broken, workspace=None)
    a, b = job(uninterrupted)["result"], job(broken)["result"]
    assert job(broken)["state"] == "completed" and a["failures"] == b["failures"] and a["risks"] == b["risks"]
    assert a["scenario_linkage"] == b["scenario_linkage"] and a["validations"] == b["validations"]


@pytest.mark.parametrize("change", ["model", "scope", "code", "locked"])
def test_a_resumed_scan_whose_inputs_changed_starts_from_the_beginning(rig, change):
    rig.fail = ("validator", lambda a, k: True)
    first = rig.start()
    assert scan_jobs.view(first)["resumable"] and store.checkpoint_stages(first)
    kw = {}
    if change == "model":
        rig.monkeypatch.setattr(pipeline, "get_model_name", lambda: "another-model")
    elif change == "scope":
        kw["scope"] = {"manifest": [], "summary": {"examined": 1, "not_examined": 0}}
    elif change == "code":
        kw["code"] = "\n\n".join(CODES) + "\n# edited"
    else:
        rig.start()                                                   # a later scan of the project changes its locked scenarios
        rig.bh.per_batch = [[failure("Brand new")]] * 3
        rig.start()
        rig.bh.per_batch = PER_BATCH
    rig.reset_calls()
    rig.resume(first, **kw)
    assert job(first)["state"] == "completed"
    assert rig.calls()["surveyor"] == 3 and rig.calls()["saboteur"] == 3          # everything ran again
    assert job(first)["resumed_from_stage"].startswith("start: inputs changed")


def test_resuming_twice_does_not_duplicate_findings_or_scan_rows(rig):
    rig.fail = ("saboteur", lambda a, k: k.get("part") == (2, 3))
    first = rig.start()
    rig.fail = ("validator", lambda a, k: True)
    rig.resume(first)                                                   # attempt 2 fails later
    assert job(first)["state"] == "failed" and job(first)["attempt"] == 2
    rig.resume(first)                                                   # attempt 3 finishes
    assert job(first)["state"] == "completed" and job(first)["attempt"] == 3
    names = [r[0] for r in db.get_db().execute("SELECT failure_mode FROM scenarios").fetchall()]
    assert len(names) == len(set(names)) == 4 and count("SELECT COUNT(*) FROM scans") == 1
    with pytest.raises(scan_jobs.ResumeRefused):
        scan_jobs.resume(first, rig.make_body())                         # a finished scan is not resumed again
    assert count("SELECT COUNT(*) FROM scans") == 1 and count("SELECT COUNT(*) FROM scenarios") == 4


def test_the_registry_and_lifecycle_are_unchanged_until_the_final_commit(rig):
    rig.fail = ("validator", lambda a, k: True)
    first = rig.start()
    assert job(first)["state"] == "failed"
    assert count("SELECT COUNT(*) FROM scenarios") == 0 and count("SELECT COUNT(*) FROM scans") == 0
    assert count("SELECT COUNT(*) FROM finding_events") == 0
    rig.resume(first)
    assert count("SELECT COUNT(*) FROM scenarios") == 4 and count("SELECT COUNT(*) FROM scans") == 1


def test_stage_outputs_are_removed_when_the_scan_completes_and_after_retention_with_the_source(rig):
    rig.fail = ("validator", lambda a, k: True)
    first = rig.start()
    assert store.checkpoint_stages(first) and job(first)["source_text"]
    rig.resume(first)
    assert store.checkpoint_stages(first) == []                        # done: the result is the record
    rig.fail = ("validator", lambda a, k: True)
    second = rig.start()
    assert store.checkpoint_stages(second)
    store.purge_sources("9999-01-01")                                  # retention period over
    assert store.checkpoint_stages(second) == [] and job(second)["source_text"] is None
    assert scan_jobs.view(second)["resumable"] is False


# ── the design's other decisions ──────────────────────────────────────────────

def test_every_stage_is_checkpointed_by_its_unit_and_the_stage_must_be_in_the_stage_list(rig):
    rig.fail = ("sre", lambda a, k: a[0].failure_mode == "F3")                                  # fails on the last finding
    first = rig.start()
    rows = {(r[0], r[1]) for r in db.get_db().execute("SELECT stage, key FROM scan_checkpoints WHERE job_id=?", (first,))}
    assert {("surveyor", "batch:0"), ("saboteur", "batch:2"), ("controls", "batch:1"), ("root_cause", "chunk:0"), ("crypto", ""),
            ("actuary", "chunk:0"), ("sre", "finding:0")} <= rows
    with pytest.raises(AssertionError):
        checkpoints.resumable("not_a_stage", "", lambda: 1, int)
    assert {s for s, _ in rows if not s.startswith("_")} <= set(STAGES)
    rig.reset_calls()
    sre_calls = []
    real = pipeline.run_sre_agent
    rig.monkeypatch.setattr(pipeline, "run_sre_agent", lambda f, *a, **k: sre_calls.append(f.failure_mode) or real(f, *a, **k))
    rig.resume(first)
    assert job(first)["state"] == "completed" and "F3" in sre_calls and len(sre_calls) == 1       # only the finding that had not finished


def test_a_cancelled_scan_is_resumable(rig):
    rig.fail = ("validator", lambda a, k: True)
    first = rig.start()
    store.finish(first, "cancelled", error_stage="validator", error_message="Cancelled by a person.", source=job(first)["source_text"])
    assert scan_jobs.view(first)["resumable"] is True
    rig.resume(first)
    assert job(first)["state"] == "completed"


def test_a_scan_that_cannot_be_resumed_is_refused_with_a_reason(rig):
    with pytest.raises(scan_jobs.ResumeRefused):
        scan_jobs.resume(999, rig.make_body())
    done = rig.start()                                                  # completed
    assert scan_jobs.view(done)["resumable"] is False
    with pytest.raises(scan_jobs.ResumeRefused):
        scan_jobs.resume(done, rig.make_body())
    pr = scan_jobs.submit("pr_check", lambda j, p: ({"ok": 1}, None))
    pr.future.result(timeout=5)
    assert scan_jobs.view(pr.job_id)["resumable"] is False


def test_the_cost_of_every_attempt_adds_up_on_the_job(rig):
    rig.fail = ("validator", lambda a, k: True)
    first = rig.start()
    store.set_stage(first, "validator", [], 0.75, None)                 # what the first attempt cost
    rig.monkeypatch.setattr("core.scan_jobs.budget._tracker", type("T", (), {"get": staticmethod(lambda: type("X", (), {"spent_usd": 0.5})())})())
    rig.resume(first)
    assert job(first)["cost_usd"] >= 1.25


def test_a_restart_says_whether_the_scan_can_be_resumed(rig):
    rig.fail = ("validator", lambda a, k: True)
    first = rig.start()
    plain = store.create("scan", None, None)
    for job_id in (first, plain):                                       # as found after a restart
        store._write("UPDATE scan_jobs SET state='running' WHERE id=?", (job_id,))
    assert scan_jobs.recover() >= 2
    assert "resume it" in job(first)["error_message"] and "resume" not in job(plain)["error_message"]


def test_checkpoints_are_not_written_without_source_retention(rig, monkeypatch):
    monkeypatch.setenv("FMEA_SOURCE_RETENTION_DAYS", "0")
    rig.fail = ("validator", lambda a, k: True)
    first = rig.start()
    assert store.checkpoint_stages(first) == [] and scan_jobs.view(first)["resumable"] is False


def test_the_resume_route_is_in_the_access_policy_and_refuses_what_cannot_resume():
    from api.policy import POLICY, PROJECT_SCOPE
    assert POLICY[("POST", "/api/scans/{scan_id}/resume")] == "scan" and PROJECT_SCOPE[("POST", "/api/scans/{scan_id}/resume")] == "scan_id"


def test_the_resume_route_resumes_a_failed_scan_on_its_own_id_and_refuses_a_second_resume(rig):
    from fastapi.testclient import TestClient
    from api.main import app
    client = TestClient(app, headers={"X-Requested-With": "fmea"})
    rig.bh.per_batch = []
    rig.bh.next_failures = [failure("Only one")]
    rig.fail = ("validator", lambda a, k: True)
    text = client.post("/api/scan", json={"code": "print('x')"}).text
    first = next(json.loads(l[5:])["job_id"] for l in text.splitlines() if l.startswith("data:") and "job_id" in l)
    view = client.get(f"/api/scans/{first}").json()
    assert view["state"] == "failed" and view["resumable"] is True and view["attempt"] == 1
    r = client.post(f"/api/scans/{first}/resume")
    assert r.status_code == 200 and r.json()["id"] == first and r.json()["attempt"] == 2
    wait_done(first)
    done = client.get(f"/api/scans/{first}").json()
    assert done["state"] == "completed" and done["resumable"] is False and done["resumed_from_stage"] == "validator"
    assert client.post(f"/api/scans/{first}/resume").status_code == 409
    assert client.post("/api/scans/9999/resume").status_code == 404


def wait_done(job_id, timeout=10.0):
    import time
    end = time.time() + timeout
    while time.time() < end and job(job_id)["state"] in ("queued", "running"):
        time.sleep(0.02)
