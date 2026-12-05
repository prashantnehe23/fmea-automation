"""
B-061 — stable finding id across API, UI and child records (ADR-041). One test group per acceptance criterion.

  AC1  ADR accepted                                 (docs; checked here by status line)
  AC2  two findings with one name keep their own controls, plans and fixes
  AC3  a finding renamed to its locked canonical name keeps its id and children
  AC4  the same finding in two scans has the same id; the fix, decision, state and adjust routes accept only ids
  AC5  stored scans from before the change load with ids (fixture snapshot)
  AC6  the `scenarios` rebuild runs once on an old-schema database and keeps everything (ADR-041, correction A)
  AC7  SARIF export carries the id (ADR-041, correction B)
  AC8  `finding_uri_token` is the one function B-087 imports
"""

import json
import re
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import memory.db as db
import workflows.fmea_pipeline as pipeline
from api.schemas import serialize_result
from core import fix_proposal as fp
from core.findings import finding_uri_token
from core.models import Action, ControlAssessment, RemediationPlan
from core.sarif import export_sarif
from test_finding_lifecycle import WS, Harness, failure

ADR = Path(__file__).resolve().parent.parent / "docs" / "decisions" / "ADR-041-stable-finding-id.md"
FIXTURE = Path(__file__).parent / "fixtures" / "b061" / "snapshot_before_b061.json"
ID = re.compile(r"^f_[0-9a-f]{16}$")
Q1 = "src/a.py:3 `os.system('ping ' + request.args['host'])`"
Q2 = "src/b.py:9 `eval(request.args['expression'])`"


@pytest.fixture
def h(monkeypatch, tmp_path):
    harness = Harness(monkeypatch, tmp_path)
    # children that differ per finding, so a mix-up between two same-name findings is visible
    monkeypatch.setattr(pipeline, "run_controls_assessor", lambda f, c: [
        ControlAssessment(failure_mode=x.failure_mode, controls={}, control_maturity="Low", gaps=[f"gap of {x.evidence}"]) for x in f])
    monkeypatch.setattr(pipeline, "run_sre_agent", lambda f, c, r, domain=None: RemediationPlan(
        failure_mode=f.failure_mode, corrective=[Action(id="c1", title=f"fix of {f.evidence}", kind="code_fix")]))
    return harness


@pytest.fixture
def api():
    from api.main import app
    return TestClient(app, headers={"x-requested-with": "fmea"})


def ids(result):
    return [f.finding_id for f in result["failures"]]


def test_ac1_the_adr_is_accepted():
    assert re.search(r"\*\*Status:\*\* Accepted \(engineer, 2026-12-05", ADR.read_text())


# ── AC2 ───────────────────────────────────────────────────────────────────────

def test_ac2_two_findings_with_one_name_keep_their_own_controls_plans_and_fixes(h, monkeypatch):
    first = h.scan([failure("Command injection", Q1), failure("Command injection", Q2)])
    a, b = ids(first)
    assert ID.match(a) and ID.match(b) and a != b
    assert {r["finding_id"] for r in db.get_locked_scenarios(first["workspace_id"])} == {a, b}      # two registry rows
    for key in ("controls", "risks", "root_causes", "remediations", "validations"):
        assert [x.finding_id for x in first[key]] == [a, b], key
    assert [c.gaps for c in first["controls"]] == [[f"gap of {Q1}"], [f"gap of {Q2}"]]

    # a rescan, findings in the other order: each keeps its own id (matched by name, then its own code quote)
    second = h.scan([failure("Command injection", Q2), failure("Command injection", Q1)], code="code v2")
    assert ids(second) == [b, a]
    assert [p.corrective[0].title for p in second["remediations"]] == [f"fix of {Q2}", f"fix of {Q1}"]

    # the stored scan gives each id its own fix target
    db.save_scan_snapshot(second["workspace_id"], 7, "fp", json.loads(json.dumps(serialize_result(second), default=str)), {"src/a.py": "x"})
    from api.routers.remediation import FixRequest, _stored_fix_target
    for fid, quote in ((a, Q1), (b, Q2)):
        failure_, action, _ = _stored_fix_target(FixRequest(workspace_id=second["workspace_id"], scan_id=7, finding_id=fid, action_id="c1"))
        assert failure_.evidence == quote and action.title == f"fix of {quote}"


# ── AC3 ───────────────────────────────────────────────────────────────────────

def test_ac3_a_finding_renamed_to_its_locked_canonical_name_keeps_its_id_and_children(h):
    q = "src/auth.py:12 `q = 'SELECT * FROM users WHERE n=' + user`"
    first = h.scan([failure("SQL injection in login", q)])
    [fid] = ids(first)
    second = h.scan([failure("Unsafe query construction", q.replace("src/auth.py", "app/login.py"))], code="code v2")
    assert [f.failure_mode for f in second["failures"]] == ["SQL injection in login"]       # canonical name restored
    assert ids(second) == [fid]
    for key in ("controls", "risks", "root_causes", "remediations", "validations"):
        assert [x.finding_id for x in second[key]] == [fid], key
    assert len(db.get_locked_scenarios(first["workspace_id"])) == 1


# ── AC4 ───────────────────────────────────────────────────────────────────────

def test_ac4_the_same_finding_in_two_scans_has_the_same_id_even_when_its_name_changes_in_the_registry(h):
    first = h.scan([failure("A", Q1), failure("B", Q2)])
    second = h.scan([failure("B", Q2), failure("A", Q1)], code="code v2")
    assert ids(second) == ids(first)[::-1]
    assert [r["finding_id"] for r in db.get_locked_scenarios(first["workspace_id"])].count(ids(first)[0]) == 1


def _stored(h, monkeypatch):
    first = h.scan([failure("Command injection", Q1)])
    ws = first["workspace_id"]
    db.save_scan_snapshot(ws, 7, "fp", json.loads(json.dumps(serialize_result(first), default=str)), {"src/a.py": "import os\n"})
    return ws, ids(first)[0]


def test_ac4_the_fix_and_decision_routes_accept_only_ids(h, api, monkeypatch):
    ws, fid = _stored(h, monkeypatch)
    monkeypatch.setattr(fp, "call_llm", lambda prompt, max_tokens=0: json.dumps(
        {"edits": [{"file": "src/a.py", "start_line": 1, "end_line": 1, "replacement": "import os  # checked"}],
         "test_code": "", "test_description": "", "reason": "r"}))
    by_id = {"workspace_id": ws, "scan_id": 7, "finding_id": fid, "action_id": "c1"}
    by_name = {"workspace_id": ws, "scan_id": 7, "failure_mode": "Command injection", "action_id": "c1"}
    for route in ("/api/remediate/finding", "/api/remediate/decision"):
        assert api.post(route, json=by_name).status_code == 422            # a name is refused
    assert api.post("/api/remediate/finding", json=by_id).status_code == 200
    assert api.post("/api/remediate/decision", json={**by_id, "decision": "rejected"}).json()["finding_id"] == fid
    assert api.post("/api/remediate/finding", json={**by_id, "finding_id": "f_" + "0" * 16}).status_code == 404


def test_ac4_the_state_and_adjustment_routes_accept_only_ids(h, api):
    first = h.scan([failure("Command injection", Q1)])
    ws, fid = first["workspace_id"], ids(first)[0]
    h.scan([failure("Other", Q2)], code="code v2")                                     # the first becomes a fix candidate
    assert api.post(f"/api/workspace/{ws}/findings/state", json={"failure_mode": "Command injection", "state": "fixed"}).status_code == 422
    assert api.post(f"/api/workspace/{ws}/findings/state", json={"finding_id": fid, "state": "fixed"}).json()["finding_id"] == fid
    listed = api.get(f"/api/workspace/{ws}/findings").json()["findings"]
    assert {f["finding_id"] for f in listed} >= {fid}
    body = {"workspace_id": ws, "new_s": 4, "new_o": 4, "new_d": 4, "justification": "because"}
    assert api.post("/api/scoring/adjustment", json={**body, "failure_mode": "Command injection"}).status_code == 422
    r = api.post("/api/scoring/adjustment", json={**body, "finding_id": fid})
    assert r.status_code == 201 and r.json()["finding_id"] == fid and r.json()["failure_mode"] == "Command injection"


def test_ac4_an_adjustment_applies_to_its_own_finding_when_two_share_a_name(h, api):
    first = h.scan([failure("Dup", Q1), failure("Dup", Q2)])
    ws = first["workspace_id"]
    a, b = ids(first)
    api.post("/api/scoring/adjustment", json={"workspace_id": ws, "finding_id": b, "new_s": 2, "new_o": 2, "new_d": 2, "justification": "x"})
    from memory.scenario_registry import get_locked_scenarios
    rows = {r["finding_id"]: r for r in get_locked_scenarios(ws)}
    assert rows[b]["rpn"] == 8 and rows[a]["rpn"] != 8


# ── AC5 ───────────────────────────────────────────────────────────────────────

def test_ac5_a_scan_stored_before_ids_loads_with_ids_on_every_record(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "t.db")
    old = json.loads(FIXTURE.read_text())
    assert not any("finding_id" in f for f in old["failures"])                       # the fixture really predates ids
    ws = db.upsert_workspace(WS)
    db.save_scan_snapshot(ws, 3, "fp", old, {})
    loaded = db.get_latest_snapshot(ws)["findings"]
    fids = [f["finding_id"] for f in loaded["failures"]]
    assert len(set(fids)) == 2 and all(ID.match(i) for i in fids)
    for key in ("controls", "risks", "root_causes", "remediations", "validations"):
        assert [x["finding_id"] for x in loaded[key]] == fids, key                   # the renamed plan pairs by position
    assert [x["finding_id"] for x in loaded["scenario_linkage"]["explanations"]] == fids
    assert [f["finding_id"] for f in db.get_snapshot_for_scan(ws, 3)["findings"]["failures"]] == fids      # stable between reads
    assert [f["finding_id"] for f in db.get_latest_snapshot(ws)["findings"]["failures"]] == fids


def test_ac5_a_result_cached_before_ids_gets_them_when_shown_again(h, monkeypatch):
    first = h.scan([failure("A", Q1)])
    cached = {"failures": [failure("A", Q1)], "controls": [], "risks": [], "root_causes": [], "remediations": [], "validations": []}
    pipeline._refresh_lifecycle(cached, WS)
    assert cached["failures"][0].finding_id == ids(first)[0]                         # the registry row's id


# ── AC6 ───────────────────────────────────────────────────────────────────────

OLD_SCENARIOS = """
CREATE TABLE workspaces (id INTEGER PRIMARY KEY AUTOINCREMENT, customer TEXT NOT NULL, project TEXT NOT NULL, function TEXT,
    business_tier TEXT, user_type TEXT, business_context TEXT, customer_learning INTEGER DEFAULT 1, created_at TEXT NOT NULL,
    UNIQUE(customer, project));
CREATE TABLE scenarios (id INTEGER PRIMARY KEY AUTOINCREMENT, workspace_id INTEGER NOT NULL REFERENCES workspaces(id),
    first_fingerprint TEXT NOT NULL, failure_mode TEXT NOT NULL, attack_chain_json TEXT, severity INTEGER, occurrence INTEGER,
    detection INTEGER, rpn INTEGER, embedding BLOB, created_at TEXT NOT NULL, UNIQUE(workspace_id, failure_mode));
CREATE TABLE adjustments (id INTEGER PRIMARY KEY AUTOINCREMENT, workspace_id INTEGER NOT NULL, failure_mode TEXT NOT NULL,
    new_s INTEGER NOT NULL, new_o INTEGER NOT NULL, new_d INTEGER NOT NULL, new_rpn INTEGER NOT NULL, justification TEXT NOT NULL,
    created_at TEXT NOT NULL);
CREATE TABLE finding_events (id INTEGER PRIMARY KEY AUTOINCREMENT, workspace_id INTEGER NOT NULL, scenario_id INTEGER,
    failure_mode TEXT NOT NULL, from_state TEXT, to_state TEXT NOT NULL, scan_id INTEGER, actor TEXT, note TEXT, at TEXT NOT NULL);
CREATE TABLE chat_threads (id INTEGER PRIMARY KEY AUTOINCREMENT, workspace_id INTEGER NOT NULL UNIQUE, summary TEXT, created_at TEXT NOT NULL);
CREATE TABLE chat_proposals (id INTEGER PRIMARY KEY AUTOINCREMENT, thread_id INTEGER NOT NULL, message_id INTEGER, snapshot_id INTEGER,
    kind TEXT NOT NULL, failure_mode TEXT NOT NULL, payload_json TEXT NOT NULL, reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'proposed', result_json TEXT, created_at TEXT NOT NULL, decided_at TEXT);
"""


def old_database(path):
    conn = sqlite3.connect(path)
    conn.executescript(OLD_SCENARIOS)
    conn.execute("INSERT INTO workspaces (customer, project, created_at) VALUES ('Old', 'Proj', 'now')")
    for name, rpn in (("SQL injection", 504), ("Card leak", 100)):
        conn.execute("INSERT INTO scenarios (workspace_id, first_fingerprint, failure_mode, attack_chain_json, severity, occurrence,"
                     " detection, rpn, created_at) VALUES (1, 'fp', ?, '[\"a\"]', 9, 8, 7, ?, 'now')", (name, rpn))
    conn.execute("INSERT INTO adjustments (workspace_id, failure_mode, new_s, new_o, new_d, new_rpn, justification, created_at)"
                 " VALUES (1, 'Card leak', 5, 5, 5, 125, 'old row', 'now')")
    conn.execute("INSERT INTO finding_events (workspace_id, scenario_id, failure_mode, to_state, at) VALUES (1, 1, 'SQL injection', 'new', 'now')")
    conn.execute("INSERT INTO finding_events (workspace_id, scenario_id, failure_mode, to_state, at) VALUES (1, NULL, 'Gone', 'removed', 'now')")
    conn.execute("INSERT INTO chat_threads (workspace_id, created_at) VALUES (1, 'now')")
    conn.execute("INSERT INTO chat_proposals (thread_id, kind, failure_mode, payload_json, reason, created_at)"
                 " VALUES (1, 'score_adjustment', 'Card leak', '{}', 'why', 'now')")
    conn.commit()
    conn.close()


def test_ac6_the_scenarios_rebuild_keeps_rows_adjustments_events_and_proposals(monkeypatch, tmp_path):
    path = tmp_path / "old.db"
    old_database(path)
    monkeypatch.setattr(db, "_DB_PATH", path)
    rows = {r["failure_mode"]: r for r in db.get_locked_scenarios(1)}
    assert set(rows) == {"SQL injection", "Card leak"} and rows["SQL injection"]["rpn"] == 504 and rows["Card leak"]["state"] == "confirmed"
    sql_id, leak_id = rows["SQL injection"]["finding_id"], rows["Card leak"]["finding_id"]
    assert ID.match(sql_id) and ID.match(leak_id) and sql_id != leak_id
    conn = db.get_db()
    assert conn.execute("SELECT finding_id FROM adjustments").fetchone()[0] == leak_id                 # child links survive
    assert conn.execute("SELECT finding_id FROM chat_proposals").fetchone()[0] == leak_id
    events = {r["failure_mode"]: r["finding_id"] for r in conn.execute("SELECT failure_mode, finding_id FROM finding_events")}
    assert events["SQL injection"] == sql_id and events["Gone"] is None        # a removed finding has no row left to point at
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE name='scenarios'").fetchone()[0]
    assert "UNIQUE(workspace_id, finding_id)" in re.sub(r"\s+", " ", sql) and "UNIQUE(workspace_id, failure_mode)" not in re.sub(r"\s+", " ", sql)
    conn.close()
    # it ran once: a second open changes nothing, and the same ids come back
    again = {r["failure_mode"]: r["finding_id"] for r in db.get_locked_scenarios(1)}
    assert again == {"SQL injection": sql_id, "Card leak": leak_id}
    # two findings may now share a name; one id cannot repeat
    db.upsert_scenario(1, "fp2", "Card leak", [], 5, 5, 5, 125, b"", identity_key="k1", finding_id="f_" + "1" * 16)
    db.upsert_scenario(1, "fp2", "Card leak", [], 5, 5, 5, 125, b"", identity_key="k2", finding_id="f_" + "2" * 16)
    db.upsert_scenario(1, "fp2", "Card leak", [], 1, 1, 1, 1, b"", finding_id="f_" + "2" * 16)           # same id: ignored
    assert [r["failure_mode"] for r in db.get_locked_scenarios(1)].count("Card leak") == 3


def test_ac6_connections_opened_at_once_rebuild_only_once(monkeypatch, tmp_path):
    import threading
    path = tmp_path / "old3.db"
    old_database(path)
    monkeypatch.setattr(db, "_DB_PATH", path)
    seen, errors = [], []

    def open_it():
        try:
            seen.append({r["failure_mode"]: r["finding_id"] for r in db.get_locked_scenarios(1)})
        except Exception as exc:                                  # a second rebuild would drop rows or raise
            errors.append(exc)
    threads = [threading.Thread(target=open_it) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert errors == [] and len(seen) == 6 and all(x == seen[0] and len(x) == 2 for x in seen)


def test_ac6_the_backfill_gives_same_name_rows_distinct_ids_in_row_order(monkeypatch, tmp_path):
    from core.findings import ensure_finding_ids
    path = tmp_path / "old2.db"
    old_database(path)
    monkeypatch.setattr(db, "_DB_PATH", path)
    ids_now = {r["failure_mode"]: r["finding_id"] for r in db.get_locked_scenarios(1)}
    # a scan stored before ids, read after the backfill, gets the registry's ids by name
    scan = ensure_finding_ids(1, {"failures": [{"failure_mode": "Card leak"}, {"failure_mode": "SQL injection"}]}, db.get_locked_scenarios(1))
    assert [f["finding_id"] for f in scan["failures"]] == [ids_now["Card leak"], ids_now["SQL injection"]]


# ── AC7 ───────────────────────────────────────────────────────────────────────

def test_ac7_sarif_export_carries_the_id_on_every_result():
    fid_a, fid_b = "f_" + "a" * 16, "f_" + "b" * 16
    result = {"failures": [{"failure_mode": "Dup", "finding_id": fid_a, "evidence": Q1, "business_impact": "x"},
                           {"failure_mode": "Dup", "finding_id": fid_b, "evidence": Q2, "business_impact": "y"}],
              "risks": [{"failure_mode": "Dup", "finding_id": fid_a, "rpn": 10, "priority": "High"},
                        {"failure_mode": "Dup", "finding_id": fid_b, "rpn": 99, "priority": "Low"}], "root_causes": []}
    out = export_sarif(result, {fid_b: "fixed"})["runs"][0]["results"]
    assert [r["properties"]["finding_id"] for r in out] == [fid_a, fid_b]
    assert [r["partialFingerprints"]["findingId/v1"] for r in out] == [fid_a, fid_b]
    assert [r["properties"]["rpn"] for r in out] == [10, 99]                           # each result has its own risk
    assert [r["properties"]["state"] for r in out] == [None, "fixed"]


def test_ac7_the_export_route_carries_the_id_and_the_state(h, api):
    first = h.scan([failure("Command injection", Q1)])
    ws, fid = first["workspace_id"], ids(first)[0]
    db.save_scan_snapshot(ws, 7, "fp", json.loads(json.dumps(serialize_result(first), default=str)), {})
    conn = db.get_db()                                       # the project that owns this workspace (customer = portfolio name)
    conn.execute("INSERT INTO portfolios (name, created_at) VALUES (?, 'now')", (WS.customer,))
    conn.execute("INSERT INTO projects (portfolio_id, name, created_at) VALUES (1, ?, 'now')", (WS.project,))
    conn.commit()
    conn.close()
    api.post(f"/api/workspace/{ws}/findings/state", json={"finding_id": fid, "state": "accepted"})
    [item] = api.get("/api/projects/1/sarif").json()["runs"][0]["results"]
    assert item["properties"]["finding_id"] == fid and item["properties"]["state"] == "accepted"


# ── AC8 ───────────────────────────────────────────────────────────────────────

def test_ac8_the_uri_token_function_is_the_one_b087_imports():
    from core import findings
    assert findings.finding_uri_token is finding_uri_token
    fid = "f_" + "0123456789abcdef"
    assert finding_uri_token(fid) == fid and "/" not in fid and fid == fid.lower()
