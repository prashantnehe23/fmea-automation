"""B-095 (engineer decision 2026-12-06): GET /api/projects/{id}/scans/active, so the UI can find a project's jobs after a reload.

Returns the project's queued and running jobs, and its latest job when that one failed or was cancelled, each as id, state and
stage (plus `resumable` for a failed or cancelled one). Read permission, project scope: a non-member gets 404, a CI token 403.
"""
import json

import pytest
from fastapi.testclient import TestClient

from api.policy import PROJECT_SCOPE, POLICY
from memory import scan_jobs as jobs
from test_b064_project_access import uid, world  # noqa: F401  (fixtures and helper)
from test_auth import CSRF, admin, app  # noqa: F401  (fixtures)


def url(world_, project=None):
    return f"/api/projects/{(project or world_.a)['id']}/scans/active"


def make(world_, state, stage="", **kw):
    job = jobs.create("scan", world_.ws_a, uid(world_.admin, "alice"))
    jobs.mark_started(job)
    if stage:
        jobs.set_stage(job, stage, [], 0.0, None)
    if state == "queued":
        jobs._write("UPDATE scan_jobs SET state='queued' WHERE id=?", (job,))
    elif state != "running":
        jobs.finish(job, state, error_stage=kw.get("error_stage"), error_message=kw.get("message"), source="x = 1\n")
    return job


def test_the_route_is_in_both_policy_tables_as_read_and_project_scoped():
    key = ("GET", "/api/projects/{project_id}/scans/active")
    assert POLICY[key] == "read" and PROJECT_SCOPE[key] == "project_id"


def test_a_member_sees_the_queued_and_running_jobs_with_only_id_state_and_stage(world):   # noqa: F811
    queued, running = make(world, "queued"), make(world, "running", "saboteur")
    rows = world.alice.get(url(world)).json()
    by = {r["id"]: r for r in rows}
    assert by[running] == {"id": running, "state": "running", "stage": "saboteur"}
    assert set(by[queued]) == {"id", "state", "stage"} and by[queued]["state"] == "queued"


def test_the_latest_job_is_listed_when_it_failed_or_was_cancelled_with_its_resumable_flag(world):    # noqa: F811
    failed = make(world, "failed", "sre", error_stage="sre", message="boom")
    row = next(r for r in world.alice.get(url(world)).json() if r["id"] == failed)
    assert row["state"] == "failed" and row["resumable"] is False and set(row) == {"id", "state", "stage", "resumable"}      # nothing finished to resume from
    jobs.put_checkpoint(failed, "surveyor", "batch:0", "{}")
    jobs.save_run(failed, "x = 1\n", None, {"batches": ["x"]})
    assert next(r for r in world.alice.get(url(world)).json() if r["id"] == failed)["resumable"] is True
    cancelled = make(world, "cancelled")
    ids = [r["id"] for r in world.alice.get(url(world)).json()]
    assert cancelled in ids and failed not in ids                                    # only the latest finished job is listed


def test_a_later_completed_job_hides_an_earlier_failed_one(world):                    # noqa: F811
    failed = make(world, "failed", error_stage="sre")
    done = make(world, "completed")
    assert failed not in [r["id"] for r in world.alice.get(url(world)).json()] and done not in [r["id"] for r in world.alice.get(url(world)).json()]


def test_another_projects_jobs_and_pull_request_checks_are_not_listed(world):         # noqa: F811
    other = jobs.create("scan", world.ws_b, uid(world.admin, "bob"))
    jobs.mark_started(other)
    pr = jobs.create("pr_check", world.ws_a, None)
    jobs.mark_started(pr)
    ids = [r["id"] for r in world.alice.get(url(world)).json()]
    assert other not in ids and pr not in ids


def test_a_project_viewer_may_read_it_and_a_non_member_gets_404(world):               # noqa: F811
    assert world.vic.get(url(world)).status_code == 200
    assert world.eve.get(url(world)).status_code == 404
    assert world.bob.get(url(world)).status_code == 404
    assert world.admin.get(url(world)).status_code == 200


def test_signing_in_is_required_and_a_ci_token_is_refused(world):                     # noqa: F811
    from api.main import app as application
    assert TestClient(application, headers=CSRF).get(url(world)).status_code == 401
    created = world.admin.post("/api/tokens", json={"name": "ci", "repos": ["alpha/api"]}).json()
    ci = TestClient(application, headers={"Authorization": f"Bearer {created['token']}", **CSRF})
    assert ci.get(url(world)).status_code == 403
