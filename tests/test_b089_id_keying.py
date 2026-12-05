"""
B-089 — finish id keying in the PR check and the actuary (builds on ADR-041).

  AC1  two same-name findings with different lifecycle states each show their own state in the PR check output
  AC2  two same-name findings keep their own locked S/O/D through a rescan
  AC3  no name-keyed pairing of findings remains in core/pr_check.py or agents/actuary.py
"""

import re
from pathlib import Path

import pytest

import memory.db as db
import workflows.fmea_pipeline as pipeline
from agents.actuary import score_all_failures
from core.models import ControlAssessment, SystemContext
from test_finding_lifecycle import failure, fid
from test_pr_check import EVIDENCE, PrHarness

ROOT = Path(__file__).resolve().parent.parent
QA = "src/payments/charge.py:10 `db.execute('UPDATE accounts SET bal=' + amount)`"
QB = "src/payments/charge.py:42 `db.execute('DELETE FROM accounts WHERE id=' + uid)`"


@pytest.fixture
def ph(monkeypatch, tmp_path):
    import core.settings as settings
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    return PrHarness(monkeypatch, tmp_path)


def ids_of(result):
    return [f.finding_id for f in result["failures"]]


def test_ac1_same_name_findings_with_different_states_each_show_their_own(ph):
    ph.scores["Injection"] = (9, 6, 6)
    first = ph.scan([failure("Injection", QA), failure("Injection", QB)])
    ws = first["workspace_id"]
    a, b = ids_of(first)
    ph.scan([failure("Injection", QB)], code="code v2")                       # the first is no longer seen: fix candidate
    db.set_scenario_state(ws, a, "fixed", actor="sam")                        # a person confirms only the first as fixed
    out = ph.check([failure("Injection", QA), failure("Injection", QB)])
    # only the fixed one came back; the one still open (b) is not "regressed", and nothing is new
    assert [r["evidence"] for r in out["regressed"]] == [QA] and out["new"] == []
    assert out["verdict"] == "fail"
    # the other way round: fix b, leave a open
    db.set_scenario_state(ws, a, "confirmed", actor="sam")
    db.set_scenario_state(ws, b, "fixed", actor="sam")
    out = ph.check([failure("Injection", QA), failure("Injection", QB)])
    assert [r["evidence"] for r in out["regressed"]] == [QB]


def test_ac2_same_name_findings_keep_their_own_locked_scores_through_a_rescan(ph, monkeypatch):
    ph.scores["Injection"] = (9, 6, 6)
    first = ph.scan([failure("Injection", QA), failure("Injection", QB)])
    a, b = ids_of(first)
    ws = first["workspace_id"]
    conn = db.get_db()                                                        # give the two different locked scores
    conn.execute("UPDATE scenarios SET severity=3, occurrence=2, detection=2, rpn=12 WHERE finding_id=?", (b,))
    conn.commit(); conn.close()
    monkeypatch.setattr(pipeline, "score_all_failures", score_all_failures)   # the real actuary: no model call when all are locked
    second = ph.scan([failure("Injection", QB), failure("Injection", QA)], code="code v2")
    by_id = {r.finding_id: r for r in second["risks"]}
    assert (by_id[a].severity, by_id[a].rpn) == (9, 9 * 6 * 6) and (by_id[b].severity, by_id[b].rpn) == (3, 12)
    assert ids_of(second) == [b, a]


def test_ac2_the_actuary_pairs_locked_scores_by_id_even_when_names_match():
    f1 = failure("Same", "a.py:1 `x`").model_copy(update={"finding_id": "f_" + "1" * 16})
    f2 = failure("Same", "b.py:1 `y`").model_copy(update={"finding_id": "f_" + "2" * 16})
    cs = [ControlAssessment(failure_mode="Same", controls={}, control_maturity="low", gaps=[])] * 2
    ctx = SystemContext(tiering={}, attack_surfaces=[], failure_domains=[])
    locked = {"f_" + "1" * 16: {"severity": 8, "occurrence": 7, "detection": 6}, "f_" + "2" * 16: {"severity": 2, "occurrence": 2, "detection": 2}}
    out = score_all_failures([f1, f2], cs, ctx, locked_rpn=locked)          # no model: both locked
    assert [r.rpn for r in out] == [336, 8]


def test_ac3_no_name_keyed_pairing_of_findings_remains():
    """Grep-based check, stated in the report: the pairing expressions B-089 replaced do not come back."""
    pr = (ROOT / "core" / "pr_check.py").read_text()
    actuary = (ROOT / "agents" / "actuary.py").read_text()
    pipe = (ROOT / "workflows" / "fmea_pipeline.py").read_text()
    for pattern in (r"by_name", r'states\.get\(n\)', r'\{r\["failure_mode"\]:', r'\{r\.failure_mode:', r'\{f\.failure_mode:'):
        assert not re.search(pattern, pr), f"core/pr_check.py: {pattern}"
    assert "locked_rpn[f.failure_mode]" not in actuary and "f.failure_mode in locked_rpn" not in actuary
    assert "failure_mode in locked_rpn" not in pipe and '{row["failure_mode"]: row' not in pipe
