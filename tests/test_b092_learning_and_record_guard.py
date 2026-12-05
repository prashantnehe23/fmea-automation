"""
B-092 — learning memory is on by default, visible and changeable per project; record mode needs an explicit flag.

  AC  learning follows the engineer-decided default (on, projects opt out) for a new project, and the setting is
      visible and changeable per project
  AC  FMEA_LLM_MODE=record without the development flag refuses, with a plain message
"""
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient

import memory.db as db


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "fmea.db")
    from api.main import app
    return TestClient(app)


def make_project(client, name="api"):
    portfolio = client.post("/api/portfolios", json={"name": "Shop"}).json()
    project = client.post(f"/api/portfolios/{portfolio['id']}/projects", json={"name": name}).json()
    return portfolio, project


def project_in_list(client, project_id):
    return next(p for po in client.get("/api/portfolios").json() for p in po["projects"] if p["id"] == project_id)


# --- learning memory ---------------------------------------------------------------------------------------------

def test_a_new_project_has_learning_on_and_the_setting_is_visible(client):
    _, project = make_project(client)
    assert project["customer_learning"] is True
    assert project_in_list(client, project["id"])["customer_learning"] is True


def test_the_setting_can_be_turned_off_and_on_per_project_and_only_for_that_project(client):
    _, one = make_project(client, "one")
    _, two = make_project(client, "two")
    assert client.patch(f"/api/projects/{one['id']}", json={"customer_learning": False}).status_code == 200
    assert project_in_list(client, one["id"])["customer_learning"] is False
    assert project_in_list(client, two["id"])["customer_learning"] is True
    client.patch(f"/api/projects/{one['id']}", json={"customer_learning": True})
    assert project_in_list(client, one["id"])["customer_learning"] is True


def test_patching_other_fields_leaves_the_learning_setting_alone(client):
    _, project = make_project(client)
    client.patch(f"/api/projects/{project['id']}", json={"customer_learning": False})
    client.patch(f"/api/projects/{project['id']}", json={"business_tier": "Tier 2"})
    assert project_in_list(client, project["id"])["customer_learning"] is False


def test_a_scan_uses_the_projects_stored_setting_not_the_request(client, monkeypatch):
    import api.routers.github as gh
    from core.scan_scope import ScopeEntry
    portfolio, project = make_project(client)
    client.patch(f"/api/projects/{project['id']}", json={"customer_learning": False})
    captured = {}
    tree = [ScopeEntry("a.py", True, "code file", "code", 8)]
    monkeypatch.setattr(gh, "list_repo", lambda url: (NS(owner="o", repo="r", branch="main"), tree, None))
    monkeypatch.setattr(gh, "fetch_contents", lambda ref, paths: ({"a.py": "print(1)"}, {}))
    monkeypatch.setattr(gh, "run_fmea", lambda code, **kw: captured.update(ws=kw["workspace"]) or {"failures": [], "risks": []})
    body = {"repo_url": "https://github.com/o/r", "workspace": {
        "customer": "Shop", "project": "api", "function": "", "business_tier": "Tier 1", "user_type": "internal_staff",
        "business_context": "", "customer_learning": True}}                          # the request says on; the project says off
    with client.stream("POST", "/api/github/scan", json=body) as r:
        "".join(r.iter_text())
    assert captured["ws"].customer_learning is False


def test_an_existing_database_gains_the_column_with_learning_on(tmp_path, monkeypatch):
    import sqlite3
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript("CREATE TABLE portfolios (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, created_at TEXT);"
                       "CREATE TABLE projects (id INTEGER PRIMARY KEY AUTOINCREMENT, portfolio_id INTEGER, name TEXT, repo_url TEXT,"
                       " business_tier TEXT, user_type TEXT, created_at TEXT);"
                       "INSERT INTO portfolios VALUES (1, 'Old', 'x'); INSERT INTO projects VALUES (1, 1, 'legacy', NULL, 'Tier 1', 'x', 'x');")
    conn.commit(); conn.close()
    monkeypatch.setattr(db, "_DB_PATH", path)
    assert db.list_portfolios()[0]["projects"][0]["customer_learning"] is True


def test_the_code_comment_no_longer_calls_learning_opt_in():
    import core.workspace as workspace
    source = open(workspace.__file__, encoding="utf-8").read()
    assert "opt-in for per-workspace learning" not in source and "opts out" in source


# --- record-mode guard --------------------------------------------------------------------------------------------

def test_record_mode_without_the_development_flag_refuses_with_a_plain_message(monkeypatch, tmp_path):
    from core import llm_replay
    monkeypatch.setenv("FMEA_LLM_MODE", "record")
    monkeypatch.setenv("FMEA_LLM_RECORDING_DIR", str(tmp_path))
    monkeypatch.delenv("FMEA_LLM_ALLOW_RECORD", raising=False)
    with pytest.raises(llm_replay.RecordModeRefused) as refused:
        llm_replay.check_mode()
    text = str(refused.value)
    assert "FMEA_LLM_ALLOW_RECORD=1" in text and "public repositories" in text and "quote" in text
    with pytest.raises(llm_replay.RecordModeRefused):                       # and no call is ever recorded
        llm_replay.record_call(object(), "openai", {})
    assert not list(tmp_path.iterdir())


def test_the_api_refuses_to_start_in_record_mode_without_the_flag(monkeypatch):
    import asyncio
    from api.main import startup
    monkeypatch.setenv("FMEA_LLM_MODE", "record")
    monkeypatch.delenv("FMEA_LLM_ALLOW_RECORD", raising=False)
    from core import llm_replay
    with pytest.raises(llm_replay.RecordModeRefused):
        asyncio.run(startup())


def test_record_mode_with_the_flag_and_the_other_modes_are_unchanged(monkeypatch):
    from core import llm_replay
    for mode in ("live", "replay", "record"):
        monkeypatch.setenv("FMEA_LLM_MODE", mode)
        monkeypatch.setenv("FMEA_LLM_ALLOW_RECORD", "1")
        llm_replay.check_mode()
    monkeypatch.delenv("FMEA_LLM_ALLOW_RECORD")
    for mode in ("live", "replay"):
        monkeypatch.setenv("FMEA_LLM_MODE", mode)
        llm_replay.check_mode()                                             # only record is guarded
