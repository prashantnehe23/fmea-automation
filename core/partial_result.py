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

# The pipeline's stages in order: the one list used by the pipeline's progress announcements and by `stages_not_run`.
STAGES = ["paths", "surveyor", "saboteur", "controls", "root_cause", "crypto", "actuary", "sre", "validator", "llm_judge", "linker", "registry", "eval"]
_FINDING_LISTS = ("failures", "controls", "risks", "root_causes", "remediations", "validations")


class ScanProgress:
    """What a scan has produced so far. The pipeline calls `enter` as each stage starts (this also sends the progress
    event) and `record` when a stage's output is final, so a spend stop knows exactly which stages finished."""

    def __init__(self, on_progress=None) -> None:
        self._on_progress = on_progress
        self.stage = ""
        self.state: dict = {}

    def enter(self, stage: str, announce: bool = True) -> None:
        assert stage in STAGES, stage
        self.stage = stage
        if announce and self._on_progress:
            self._on_progress(stage)

    def record(self, **state) -> None:
        self.state.update({k: list(v) if k in _FINDING_LISTS or k == "judge_verdicts" else v for k, v in state.items()})

    def stages_not_run(self) -> list[str]:
        """The stage the ceiling stopped, and every stage after it ('' = stopped before the first stage began)."""
        return STAGES[STAGES.index(self.stage):] if self.stage else STAGES[1:]


def build(exc: BaseException, progress: ScanProgress, code: str, scope: dict | None, workspace) -> dict:
    local = progress.state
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
        "validations": validations, "evaluation": evaluation, "judge_verdicts": local.get("judge_verdicts") or [], "drift_alerts": [],
        "workspace": workspace, "workspace_id": local.get("workspace_id"), "db_scan_id": None, "fingerprint": "",
        "from_cache": False, "registry_locked": False, "new_scenarios": [], "lifecycle_changes": {}, "fix_candidates": [],
        "scope": scope, "batches": local.get("parts") or 1, "discovery": local.get("discovery") or {"mode": "scenarios"},
        "crypto_inventory": crypto_scan.scan_for_pipeline(code, scope, None, False, local.get("crypto_extra")),
        "model_replies_cut": get_salvage_count(), "model": get_model_name(), "provider": provider_for_model(get_model_name()),
        "remediation_limit": {"limit": 0, "skipped": []},
        "budget_reached": True, "budget_message": str(exc), "stages_not_run": progress.stages_not_run(),
        **{k: local[k] for k in ("chains", "chains_stats") if k in local},       # B-079: only when the linker stage finished
    }
