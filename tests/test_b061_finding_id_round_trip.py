"""B-061 (ADR-041): a finding read back from storage keeps its finding_id.

FailureMode's input coercion keeps only the fields a model may write, so `FailureMode(**stored)` dropped the stable id.
Every place that rebuilds a stored finding now uses `core.findings.failure_from_stored`. A model's own `finding_id` is still
ignored (a model must not choose ids: a carried id is kept by the registry matcher).
"""
import json

import pytest

from core.findings import failure_from_stored
from core.models import ControlAssessment, FailureMode, RemediationPlan, RiskScore, RootCause, ValidationResult

FID = "f_0123456789abcdef"


def failure(**kw):
    f = FailureMode(failure_mode="SQL injection", attack_chain=["a", "b"], business_impact="i", blast_radius="b", trigger="t", evidence="a.py:1 `x`", **kw)
    return f.model_copy(update={"finding_id": FID})


def result():
    return {"failures": [failure()], "risks": [RiskScore(finding_id=FID, failure_mode="SQL injection", severity=5, occurrence=5, detection=5, rpn=125,
                                                         priority="High", justification="j", severity_rationale="", occurrence_rationale="",
                                                         detection_rationale="")]}


def test_the_helper_restores_the_id_and_the_constructor_still_ignores_one_a_model_wrote():
    stored = failure().model_dump()
    assert failure_from_stored(stored).finding_id == FID
    assert FailureMode(**stored).finding_id == ""                                    # a model's own id is never taken
    assert failure_from_stored({**stored, "finding_id": "not-an-id"}).finding_id == ""
    assert failure_from_stored({k: v for k, v in stored.items() if k != "finding_id"}).finding_id == ""


@pytest.mark.parametrize("model, extra", [
    (ControlAssessment, dict(controls={}, control_maturity="Low", gaps=[])),
    (RemediationPlan, dict(fixes=["f"])),
    (RootCause, dict()),
    (ValidationResult, dict(verdict="ok")),
])
def test_the_other_per_finding_models_already_keep_the_id(model, extra):
    assert model(**model(finding_id=FID, failure_mode="A", **extra).model_dump()).finding_id == FID


@pytest.mark.parametrize("module, write, read", [("memory.analysis_cache", "_serialize_result", "_deserialize_result"),
                                                  ("memory.workspace_store", "_serialize", "_deserialize")])
def test_a_cached_scan_keeps_the_finding_ids_of_its_findings(module, write, read):
    import importlib
    store = importlib.import_module(module)
    back = getattr(store, read)(json.loads(json.dumps(getattr(store, write)(result()))))
    assert [f.finding_id for f in back["failures"]] == [FID]


def test_the_stored_fix_target_keeps_the_finding_id(monkeypatch):
    from api.routers import remediation
    plan = RemediationPlan(finding_id=FID, failure_mode="SQL injection", fixes=["Use parameters"])
    from core.actions import plan_actions
    corrective, _ = plan_actions(plan)
    snapshot = {"id": 1, "findings": {"failures": [failure().model_dump()], "remediations": [plan.model_dump()]}}
    monkeypatch.setattr(remediation.db, "get_snapshot_for_scan", lambda *a: snapshot)
    monkeypatch.setattr(remediation.db, "get_snapshot_files", lambda *a: {"a.py": "x = 1\n"})
    req = remediation.FixRequest(workspace_id=1, scan_id=1, finding_id=FID, action_id=corrective[0].id)
    found, _, _ = remediation._stored_fix_target(req)
    assert found.finding_id == FID


def test_imported_findings_stored_with_an_id_keep_it():
    stored = {**failure().model_dump(), "source": "import:semgrep"}
    assert failure_from_stored(stored).finding_id == FID and failure_from_stored(stored).source == "import:semgrep"
