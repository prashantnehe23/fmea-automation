"""
core/partial_result.py — B-063: what a scan returns when its spend ceiling is reached part-way.

The scan stops at the stage boundary, nothing more is spent, and the findings found so far are returned (not an error):
findings that were not scored carry `budget_stopped` and no remediation text, and the result lists the stages not run
and, through `scope`, the files not examined. A partial result is never saved to the registry, the cache or the learning memory.
"""

from __future__ import annotations

from agents.evaluator import evaluate_pipeline
from core import crypto_scan
from core.llm import get_call_count, get_model_name, get_salvage_count
from core.models import ControlAssessment, FailureMode, RemediationPlan, RiskScore, RootCause, ScenarioLinkageReport, SystemContext, ValidationResult
from core.providers import provider_for_model

STAGES = ["paths", "surveyor", "saboteur", "controls", "root_cause", "actuary", "sre", "validator", "llm_judge"]


def stages_not_run(stopped_in: str) -> list[str]:
    """The stage the ceiling stopped, and every stage after it ('' = stopped before any stage announced itself)."""
    return STAGES[STAGES.index(stopped_in):] if stopped_in in STAGES else list(STAGES[1:])


def _locals_of(exc: BaseException, function_name: str) -> dict:
    """The pipeline's own variables at the moment it stopped: what had been found by then."""
    tb = exc.__traceback__
    found: dict = {}
    while tb is not None:
        if tb.tb_frame.f_code.co_name == function_name:
            found = tb.tb_frame.f_locals
        tb = tb.tb_next
    return found


def build(exc: BaseException, stopped_in: str, code: str, scope: dict | None, workspace) -> dict:
    local = _locals_of(exc, "_run_fmea")
    failures: list[FailureMode] = list(local.get("failures") or [])
    n = len(failures)

    def aligned(name: str, make):
        items = local.get(name) or []
        return list(items) if len(items) == n else [make(f) for f in failures]

    scored = len(local.get("risks") or []) == n and n > 0
    controls_in = local.get("controls") or []
    controls = [controls_in[k] if len(controls_in) == n and controls_in[k] is not None else
                ControlAssessment(failure_mode=f.failure_mode, controls={}, control_maturity="Not assessed", gaps=[])
                for k, f in enumerate(failures)]
    risks = aligned("risks", lambda f: RiskScore(
        failure_mode=f.failure_mode, finding_id=f.finding_id, severity=0, occurrence=0, detection=0, rpn=0, priority="Not scored",
        priority_reason="The spend limit was reached before this finding was scored.", justification="",
        severity_rationale="", occurrence_rationale="", detection_rationale="", budget_stopped=True))
    remediations = aligned("remediations", lambda f: RemediationPlan(failure_mode=f.failure_mode, finding_id=f.finding_id))
    if not scored:
        remediations = [RemediationPlan(failure_mode=f.failure_mode, finding_id=f.finding_id) for f in failures]
    validations = aligned("validations", lambda f: ValidationResult(failure_mode=f.failure_mode, finding_id=f.finding_id))
    root_causes = aligned("root_causes", lambda f: RootCause(failure_mode=f.failure_mode, finding_id=f.finding_id))
    context = local.get("context") or SystemContext(tiering={}, attack_surfaces=[], failure_domains=[])
    linkage = local.get("scenario_linkage") or ScenarioLinkageReport(explanations=[], cross_cutting_themes="")
    evaluation = evaluate_pipeline(context=context, failures=failures, controls=controls, risks=risks,
                                   remediations=remediations, validations=validations, llm_calls=get_call_count())
    return {
        "context": context, "failures": failures, "controls": controls, "risks": risks, "root_causes": root_causes,
        "imported": {"added": 0, "merged": 0}, "remediations": remediations, "scenario_linkage": linkage,
        "validations": validations, "evaluation": evaluation, "judge_verdicts": [], "drift_alerts": [],
        "workspace": workspace, "workspace_id": local.get("workspace_id"), "db_scan_id": None, "fingerprint": "",
        "from_cache": False, "registry_locked": False, "new_scenarios": [], "lifecycle_changes": {}, "fix_candidates": [],
        "scope": scope, "batches": len(local.get("parts") or [code]), "discovery": local.get("discovery_report") or {"mode": "scenarios"},
        "crypto_inventory": crypto_scan.scan_for_pipeline(code, scope, None, False),
        "model_replies_cut": get_salvage_count(), "model": get_model_name(), "provider": provider_for_model(get_model_name()),
        "remediation_limit": {"limit": 0, "skipped": []},
        "budget_reached": True, "budget_message": str(exc), "stages_not_run": stages_not_run(stopped_in),
    }
