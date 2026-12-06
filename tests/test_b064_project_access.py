"""B-064 (ADR-027 amendment): project membership and project-scoped access."""
import re
import sqlite3
from types import SimpleNamespace

import pytest

import core.settings as settings
import memory.db as db
from api.policy import CENTRAL_SCOPES, POLICY, PROJECT_SCOPE
from core import access, auth, repo_credentials
from memory import migrations, project_members as pm, scan_jobs as jobs
from test_auth import CSRF, _client, _user, admin, app  # noqa: F401  (fixtures)

DENIED = "Not found."                                    # what core/access.py answers a non-member
READ_ONLY = "Your role on this project does not allow this."


def ns(customer, project):
    return SimpleNamespace(customer=customer, project=project, function="", business_tier="Tier 1", user_type="external_customers",
                           business_context="", customer_learning=True)


def uid(admin, username):
    return next(u["id"] for u in admin.get("/api/users").json() if u["username"] == username)


def member(admin, project_id, username, role="member"):
    r = admin.put(f"/api/projects/{project_id}/members/{uid(admin, username)}", json={"role": role})
    assert r.status_code == 200, r.text


@pytest.fixture
def world(app, admin):                                        # noqa: F811
    """Two teams: alice (member) and vic (project viewer) on Alpha/api; bob on Beta/web; eve on neither."""
    a_portfolio = admin.post("/api/portfolios", json={"name": "Alpha"}).json()
    b_portfolio = admin.post("/api/portfolios", json={"name": "Beta"}).json()
    a = admin.post(f"/api/portfolios/{a_portfolio['id']}/projects", json={"name": "api", "repo_url": "https://github.com/alpha/api"}).json()
    b = admin.post(f"/api/portfolios/{b_portfolio['id']}/projects", json={"name": "web", "repo_url": "https://github.com/beta/web"}).json()
    clients = {name: _user(admin, name, "security_engineer") for name in ("alice", "vic", "bob", "eve")}      # may do everything their projects allow
    member(admin, a["id"], "alice")
    member(admin, a["id"], "vic", "viewer")
    member(admin, b["id"], "bob")
    ws_a, ws_b = db.upsert_workspace(ns("Alpha", "api")), db.upsert_workspace(ns("Beta", "web"))
    finding = "f_" + "a" * 16
    db.upsert_scenario(ws_a, "fp", "SQL injection", ["a"], 9, 8, 7, 504, b"", finding_id=finding)
    scan_row = db.save_scan(ws_a, "fp", "{}", 1, 0.1)
    db.save_scan_snapshot(ws_a, scan_row, "fp", {"failures": [{"failure_mode": "SQL injection", "finding_id": finding}], "risks": [],
                                                 "remediations": [], "workspace_id": ws_a}, {"a.py": "x = 1\n"})
    job = jobs.create("scan", ws_a, uid(admin, "alice"))
    jobs.mark_started(job)
    jobs.finish(job, "completed", result={"failures": [], "risks": [], "workspace_id": ws_a, "db_scan_id": scan_row}, source="x = 1\n")
    thread = db.get_or_create_chat_thread(ws_a)
    snapshot = db.get_latest_snapshot(ws_a)
    proposal = db.create_proposal(thread["id"], snapshot["id"], "score_adjustment", "SQL injection",
                                  {"severity": 7, "occurrence": 5, "detection": 5}, "why", finding)
    from api.store import remediation_owner, remediation_store
    remediation_store[1], remediation_owner[1] = [], {"workspace_id": ws_a, "user_id": uid(admin, "alice")}
    return SimpleNamespace(admin=admin, a=a, b=b, ws_a=ws_a, ws_b=ws_b, a_portfolio=a_portfolio, b_portfolio=b_portfolio, job=job,
                           proposal=proposal, finding=finding, scan_row=scan_row, **clients)


# ── every route says how it finds its project ────────────────────────────────────────────────────────────────────

def test_every_route_in_the_policy_table_is_in_the_project_scope_table_and_vice_versa():
    assert set(PROJECT_SCOPE) == set(POLICY)
    for (method, path), scope in PROJECT_SCOPE.items():
        if scope in CENTRAL_SCOPES:
            assert "{" + scope + "}" in path or scope == "workspace_id", (method, path, scope)   # (the SARIF import takes it in the query)
        else:
            assert scope in {"public", "org", "list"} or scope.startswith("body:"), (method, path, scope)
        if POLICY[(method, path)] == "public":
            assert scope == "public"
        if "/projects/{project_id}" in path or "/workspace/{workspace_id}" in path:
            assert scope != "org", (method, path)


# ── the policy matrix: member, project viewer, non-member, administrator, on every path-scoped route ───────────

def concrete(path, w):
    return (path.replace("{project_id}", str(w.a["id"])).replace("{workspace_id}", str(w.ws_a))
            .replace("{portfolio_id}", str(w.a_portfolio["id"])).replace("{scan_id}", str(w.job))
            .replace("{proposal_id}", str(w.proposal)).replace("{remediation_id}", "1")
            .replace("{label}", "x").replace("{user_id}", "999999"))


def routes(kind_filter):
    return [(m, p) for (m, p), s in PROJECT_SCOPE.items() if s in CENTRAL_SCOPES and "{" in p and kind_filter(POLICY[(m, p)], p)]


def detail(response):
    """The error message of a JSON error response ('' for anything else, e.g. an event stream)."""
    try:
        body = response.json()
    except ValueError:
        return ""
    return body.get("detail") if isinstance(body, dict) else ""


def call(client, method, path, query=""):
    return client.request(method, path + query, json={} if method in ("POST", "PUT", "PATCH") else None)


READS = routes(lambda perm, path: perm == "read" and "members/{user_id}" not in path)
WRITES = routes(lambda perm, path: perm != "read" and path != "/api/portfolios/{portfolio_id}")      # (deleting a portfolio has its own test)
IMPORT = ("POST", "/api/import/sarif")


@pytest.mark.parametrize("method,path", READS)
def test_matrix_reads_a_non_member_gets_404_and_every_member_does_not(world, method, path):
    url = concrete(path, world)
    assert detail(call(world.bob, method, url)) == DENIED, (method, path)          # another team
    assert detail(call(world.eve, method, url)) == DENIED, (method, path)          # nobody's member
    for who in (world.alice, world.vic, world.admin):
        r = call(who, method, url)
        assert detail(r) != DENIED, (method, path, r.text[:120])


@pytest.mark.parametrize("method,path", WRITES)
def test_matrix_writes_non_members_get_404_viewers_403_members_and_admins_through(world, method, path):
    url = concrete(path, world)
    perm = POLICY[(method, path)]
    assert detail(call(world.bob, method, url)) == DENIED, (method, path)
    assert detail(call(world.eve, method, url)) == DENIED, (method, path)
    r = call(world.vic, method, url)                           # the organisation role allows it: the project role (viewer) decides
    assert r.status_code == 403 and detail(r) in (READ_ONLY, "Your role on this portfolio's projects is read-only."), (method, path, r.text[:120])
    r = call(world.admin, method, url)
    assert detail(r) != DENIED, (method, path)


def test_the_sarif_import_that_names_its_workspace_in_the_query_is_scoped_too(world):
    url = f"/api/import/sarif?workspace_id={world.ws_a}"
    assert world.bob.post(url, content=b"{}").json()["detail"] == DENIED
    assert world.vic.post(url, content=b"{}").json()["detail"] == READ_ONLY
    assert world.alice.post(url, content=b"{}").json().get("detail") != DENIED


# ── routes that carry their project in the request body ──────────────────────────────────────────────────────────

def test_body_scoped_routes_hide_another_teams_project_and_keep_a_viewer_read_only(world):
    ws = world.ws_a
    cases = [
        ("/api/chat", {"workspace_id": ws, "message": "hi"}),
        ("/api/chat/stream", {"workspace_id": ws, "message": "hi"}),
        ("/api/scoring/adjustment", {"workspace_id": ws, "finding_id": world.finding, "failure_mode": "x", "new_s": 5, "new_o": 5, "new_d": 5,
                                     "justification": "because"}),
        ("/api/remediate/finding", {"workspace_id": ws, "scan_id": world.scan_row, "finding_id": world.finding, "action_id": "c1"}),
        ("/api/remediate/decision", {"workspace_id": ws, "scan_id": world.scan_row, "finding_id": world.finding, "action_id": "c1", "decision": "rejected"}),
        ("/api/remediate", {"scan_id": world.job}),
        ("/api/scan", {"code": "x", "workspace": {"customer": "Alpha", "project": "api"}}),
        ("/api/workspace", {"customer": "Alpha", "project": "api"}),
    ]
    for path, body in cases:
        assert detail(world.bob.post(path, json=body)) == DENIED, path
        assert detail(world.eve.post(path, json=body)) == DENIED, path
        assert world.vic.post(path, json=body).status_code in (403, 404), path
        assert detail(world.alice.post(path, json=body)) != DENIED, path
    assert world.vic.post("/api/scoring/adjustment", json=cases[2][1]).status_code == 403          # a project viewer reads only
    assert detail(world.bob.post("/api/github/scan", json={"repo_url": "https://github.com/alpha/api",
                                                              "workspace": {"customer": "Alpha", "project": "api"}})) == DENIED


def test_a_pull_request_check_for_another_teams_repository_is_not_found_for_a_person(world):
    r = world.bob.post("/api/pr-check", json={"repo": "alpha/api", "head_sha": "abcdef1"})
    assert r.status_code == 404 and r.json()["detail"] == DENIED           # security engineers hold pr_check; the project is not bob's
    assert detail(world.vic.post("/api/pr-check", json={"repo": "alpha/api", "head_sha": "abcdef1"})) == READ_ONLY


# ── lists show only what the person may see ──────────────────────────────────────────────────────────────────────

def test_lists_are_filtered_to_the_persons_projects(world):
    names = lambda c: {p["name"] for pf in c.get("/api/portfolios").json() for p in pf["projects"]}          # noqa: E731
    assert names(world.alice) == {"api"} and names(world.bob) == {"web"} and names(world.eve) == set()
    assert names(world.admin) == {"api", "web"}
    ws_names = lambda c: {w["project"] for w in c.get("/api/workspace").json()}                                  # noqa: E731
    assert ws_names(world.bob) <= {"web"} and "api" not in ws_names(world.bob)


def test_a_new_portfolio_with_no_project_is_listed_for_everyone_until_it_has_projects(world):
    created = world.eve.post("/api/portfolios", json={"name": "Gamma"}).json()
    assert "Gamma" in {pf["name"] for pf in world.alice.get("/api/portfolios").json()}
    project = world.eve.post(f"/api/portfolios/{created['id']}/projects", json={"name": "svc"}).json()
    assert "Gamma" not in {pf["name"] for pf in world.alice.get("/api/portfolios").json()}      # now it has a project alice cannot see
    assert pm.role_of(project["id"], uid(world.admin, "eve")) == "owner"                         # the creator owns it


# ── membership: effective permission, no default access, owners, audit ─────────────────────────────────────────────

def test_effective_permission_is_the_lower_of_the_organisation_role_and_the_project_role(world):
    rita = _user(world.admin, "rita", "viewer")                       # organisation role viewer ...
    member(world.admin, world.a["id"], "rita", "owner")              # ... but a project owner
    assert rita.get(f"/api/workspace/{world.ws_a}/scenarios").status_code == 200
    assert rita.post("/api/scan", json={"code": "x", "workspace": {"customer": "Alpha", "project": "api"}}).status_code == 403   # org role decides
    assert world.vic.post(f"/api/workspace/{world.ws_a}/findings/state", json={"finding_id": world.finding, "state": "accepted"}).status_code == 403
    assert world.vic.get(f"/api/workspace/{world.ws_a}/findings").status_code == 200                                              # project viewer reads


def test_a_new_user_sees_nothing_until_added_and_risk_managers_and_viewers_see_only_their_projects(world):
    fresh = _user(world.admin, "newbie", "risk_manager")
    assert fresh.get(f"/api/workspace/{world.ws_a}/findings").json()["detail"] == DENIED
    assert {p["name"] for pf in fresh.get("/api/portfolios").json() for p in pf["projects"]} == set()
    member(world.admin, world.a["id"], "newbie", "viewer")
    assert fresh.get(f"/api/workspace/{world.ws_a}/findings").status_code == 200


def test_owners_and_administrators_manage_members_and_it_is_audited(world):
    pid = world.a["id"]
    assert world.alice.put(f"/api/projects/{pid}/members/{uid(world.admin, 'eve')}", json={"role": "member"}).status_code == 403   # a member cannot
    assert world.bob.put(f"/api/projects/{pid}/members/{uid(world.admin, 'eve')}", json={"role": "member"}).json()["detail"] == DENIED
    member(world.admin, pid, "alice", "owner")
    r = world.alice.put(f"/api/projects/{pid}/members/{uid(world.admin, 'eve')}", json={"role": "member"})
    assert r.status_code == 200 and world.eve.get(f"/api/workspace/{world.ws_a}/findings").status_code == 200
    assert {m["username"]: m["role"] for m in world.vic.get(f"/api/projects/{pid}/members").json()}["eve"] == "member"
    assert world.alice.put(f"/api/projects/{pid}/members/{uid(world.admin, 'eve')}", json={"role": "boss"}).status_code == 422
    assert world.alice.delete(f"/api/projects/{pid}/members/{uid(world.admin, 'eve')}").json() == {"removed": True}
    assert world.eve.get(f"/api/workspace/{world.ws_a}/findings").json()["detail"] == DENIED          # removal takes effect at once
    actions = [r["action"] for r in auth._query("SELECT action FROM audit_events")]
    assert {"project_member_added", "project_member_changed", "project_member_removed"} <= set(actions)


def test_a_project_keeps_its_last_owner_unless_an_administrator_removes_them(world):
    pid = world.a["id"]
    assert world.admin.delete(f"/api/projects/{pid}/members/{uid(world.admin, 'root')}").json() == {"removed": True}      # the creator's own row
    member(world.admin, pid, "alice", "owner")
    alice = uid(world.admin, "alice")
    assert world.alice.delete(f"/api/projects/{pid}/members/{alice}").status_code == 409
    assert world.alice.put(f"/api/projects/{pid}/members/{alice}", json={"role": "member"}).status_code == 409
    assert world.admin.delete(f"/api/projects/{pid}/members/{alice}").json() == {"removed": True}


# ── a workspace with no project, jobs, proposals, remediation ───────────────────────────────────────────────────

def test_a_project_less_workspace_is_visible_to_its_creator_and_administrators_only(world):
    ws = db.upsert_workspace(ns("Adhoc", "scratch"), created_by=uid(world.admin, "eve"))
    assert world.eve.get(f"/api/workspace/{ws}/scenarios").status_code == 200
    assert world.admin.get(f"/api/workspace/{ws}/scenarios").status_code == 200
    assert world.alice.get(f"/api/workspace/{ws}/scenarios").json()["detail"] == DENIED


def test_a_scan_job_is_visible_through_its_project_and_a_job_without_one_to_its_creator(world):
    assert world.alice.get(f"/api/scans/{world.job}").status_code == 200 and world.vic.get(f"/api/scans/{world.job}").status_code == 200
    assert world.bob.get(f"/api/scans/{world.job}").json()["detail"] == DENIED
    assert world.bob.get(f"/api/scans/{world.job}/events").json()["detail"] == DENIED
    assert world.vic.post(f"/api/scans/{world.job}/cancel").status_code == 403
    loose = jobs.create("scan", None, uid(world.admin, "eve"))
    assert world.eve.get(f"/api/scans/{loose}").status_code == 200
    assert world.alice.get(f"/api/scans/{loose}").json()["detail"] == DENIED
    assert world.admin.get(f"/api/scans/{loose}").status_code == 200
    assert world.alice.get(f"/api/scan/{world.job}").status_code == 200 and world.bob.get(f"/api/scan/{world.job}").status_code == 404


def test_deleting_a_portfolio_needs_every_project_in_it(world):
    pid = world.a_portfolio["id"]
    assert world.bob.delete(f"/api/portfolios/{pid}").json()["detail"] == DENIED
    assert world.vic.delete(f"/api/portfolios/{pid}").status_code == 403           # sees it, may not change it
    assert world.admin.delete(f"/api/portfolios/{pid}").status_code == 200
    assert pm.list_members(world.a["id"]) == []                                    # its memberships went with it


# ── tokens and stored repository credentials ─────────────────────────────────────────────────────────────────────

def test_a_scan_of_a_repository_outside_a_ci_tokens_list_is_refused(world):
    created = world.admin.post("/api/tokens", json={"name": "ci", "repos": ["alpha/api", "alpha/lib"]}).json()
    assert created["repos"] == ["alpha/api", "alpha/lib"]
    from fastapi.testclient import TestClient
    from api.main import app as application
    ci = TestClient(application, headers={"Authorization": f"Bearer {created['token']}"})
    refused = ci.post("/api/pr-check", json={"repo": "beta/web", "head_sha": "abcdef1"})
    assert refused.status_code == 403 and "limited to alpha/api, alpha/lib" in refused.json()["detail"]
    assert ci.post("/api/pr-check", json={"repo": "alpha/api", "head_sha": "abcdef1"}).status_code != 403
    wildcard = world.admin.post("/api/tokens", json={"name": "ci2", "repos": ["alpha/*"]}).json()
    assert auth.repo_allowed(["alpha/*"], "Alpha/Anything") and not auth.repo_allowed(["alpha/*"], "beta/web")
    assert wildcard["repos"] == ["alpha/*"]


def test_a_stored_token_with_a_repository_list_is_not_used_for_another_repository(monkeypatch, tmp_path):
    from core import github_fetcher
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    from cryptography.fernet import Fernet
    monkeypatch.setenv("FMEA_SECRET_KEY", Fernet.generate_key().decode())
    repo_credentials.set_token("acme", "github_pat_" + "x" * 20, repos=["acme/shop"])
    assert repo_credentials.list_credentials()[0]["repos"] == ["acme/shop"]
    monkeypatch.setattr(github_fetcher, "_get_json", lambda *a, **k: pytest.fail("no request may be made"))
    monkeypatch.setattr(github_fetcher, "_try_branches", lambda *a, **k: pytest.fail("no request may be made"))
    with pytest.raises(github_fetcher.RepoAccessError) as e:
        github_fetcher.list_repo("https://github.com/acme/other")
    assert e.value.code == "repo_not_allowed" and "limited to acme/shop" in e.value.message and "acme/other" in e.value.message
    repo_credentials.check_allowed("acme", "shop")                       # the listed repository passes
    repo_credentials.set_token("acme", "github_pat_" + "x" * 20)         # saving without a list makes it unrestricted again
    repo_credentials.check_allowed("acme", "other")


def test_the_preview_route_refuses_a_repository_outside_the_stored_tokens_list(world, monkeypatch, tmp_path):
    from cryptography.fernet import Fernet
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings2.json")
    monkeypatch.setenv("FMEA_SECRET_KEY", Fernet.generate_key().decode())
    repo_credentials.set_token("beta", "github_pat_" + "y" * 20, repos=["beta/web"])
    r = world.admin.post("/api/github/preview", json={"repo_url": "https://github.com/beta/secret"})
    assert r.status_code == 400 and "limited to beta/web" in r.json()["detail"]


# ── migration of an existing install ─────────────────────────────────────────────────────────────────────────────

def test_existing_installs_migrate_with_every_user_a_member_of_every_project_and_workspaces_linked(tmp_path, monkeypatch):
    path = tmp_path / "before.db"
    migrations.ensure_schema(path, db.MIGRATIONS[:4])                    # the schema as released before membership
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO portfolios (id, name, created_at) VALUES (1, 'Shop', 'now')")
    for pid, name in ((1, "api"), (2, "web")):
        conn.execute("INSERT INTO projects (id, portfolio_id, name, created_at) VALUES (?, 1, ?, 'now')", (pid, name))
    for u, role in ((1, "admin"), (2, "developer"), (3, "viewer")):
        conn.execute("INSERT INTO users (id, username, display_name, role, created_at) VALUES (?, ?, ?, ?, 'now')", (u, f"u{u}", f"u{u}", role))
    conn.execute("INSERT INTO workspaces (customer, project, created_at) VALUES ('Shop', 'api', 'now')")
    conn.execute("INSERT INTO workspaces (customer, project, created_at) VALUES ('Adhoc', 'scratch', 'now')")
    conn.execute("INSERT INTO api_tokens (name, token_hash, hint, created_at, scope_repo) VALUES ('ci', 'h', '••••', 'now', 'acme/shop')")
    conn.commit()
    conn.close()
    monkeypatch.setattr(db, "_DB_PATH", path)
    migrations.forget()
    db.get_locked_scenarios(1)                                           # first open runs migration 5
    conn = sqlite3.connect(path)
    members = {(r[0], r[1]) for r in conn.execute("SELECT project_id, user_id FROM project_members")}
    assert members == {(p, u) for p in (1, 2) for u in (1, 2, 3)}        # nothing disappears on upgrade
    assert {r[0] for r in conn.execute("SELECT role FROM project_members")} == {"member"}
    linked = dict(conn.execute("SELECT project, project_id FROM workspaces").fetchall())
    assert linked == {"api": 1, "scratch": None}                         # linked by name; ad-hoc ones stay project-less
    assert conn.execute("SELECT scope_repos FROM api_tokens").fetchone()[0] == '["acme/shop"]'
    conn.close()
    assert migrations.user_version(path) == max(m.version for m in db.MIGRATIONS)
