from __future__ import annotations

import logging

from agents.actuary import score_all_failures
from agents.controls_assessor import run_controls_assessor
from agents.evaluator import evaluate_pipeline
from agents.llm_judge import JudgeVerdict, run_llm_judge
from agents.root_cause_agent import run_root_cause_analyst
from agents.saboteur import run_saboteur
from core.path_discovery import PathDiscovery, _key as _path_key, discover_exploit_paths, paths_to_failures
from agents.scenario_linkage import run_scenario_linkage
from agents.sre_agent import run_sre_agent
from agents.surveyor import run_surveyor
from agents.validator import run_validator
from core import agent_scores, budget, chain_linker, checkpoints, crypto_scan, crypto_stage, parallel, partial_result, trace
from core.job_context import ScanCommitError
from core.partial_result import ScanProgress
from core.line_numbers import number_lines
from core.batch_merge import merge_contexts, merge_failures, merge_linkage
from core.llm import call_llm, get_call_count, get_model_name, get_salvage_count, reset_call_count
from core.providers import provider_for_model
from core.findings import ensure_finding_ids, failure_from_stored, finding_identity, match_finding_ids
from core.models import ControlAssessment, FailureMode, RemediationPlan, RiskScore, RootCause, ScenarioLinkageReport, SystemContext, ValidationResult
from core.sarif import _where, merge_by_place, merge_imported
from core.priority import exploit_confirmed_from, guarded_severity, priority_for
from core.telemetry import agent_span, clear_scan_context, get_run_id, set_scan_context
from memory import eval_store, workspace_store
import memory.db as _db
from memory.scenario_registry import (
    clear_registry,
    expected_names,
    find_by_identity,
    find_matching_scenario,
    fix_candidates,
    get_locked_scenarios,
    prepare_registration,
    previous_names,
    record_scan_outcome,
    register_new_scenarios,
    scenario_count,
)

def apply_validation(risk, validation):
    """Apply the validator's score adjustments to an unlocked risk and re-derive its priority."""
    adj_s = guarded_severity(
        risk.severity, max(1, min(10, risk.severity + validation.severity_adjustment)), validation)
    adj_o = max(1, min(10, risk.occurrence + validation.occurrence_adjustment))
    adj_d = max(1, min(10, risk.detection + validation.detection_adjustment))
    priority, reason = priority_for(adj_s, adj_o, adj_d, exploit_confirmed_from(validation))
    return risk.model_copy(update={
        "severity": adj_s, "occurrence": adj_o, "detection": adj_d,
        "rpn": adj_s * adj_o * adj_d, "priority": priority, "priority_reason": reason,
    })


def _refresh_lifecycle(cached: dict, workspace) -> None:
    """A cached scan is shown again, possibly after people decided things or the code was reverted: apply the
    lifecycle rules to the registry and replace the stale lifecycle fields stored with the cached result."""
    cached["lifecycle_changes"], cached["fix_candidates"] = {}, []
    if workspace is None:
        return
    try:
        workspace_id = _db.upsert_workspace(workspace)
        locked = get_locked_scenarios(workspace_id)
        ensure_finding_ids(workspace_id, cached, locked)          # B-061: a result cached before ids existed gets them
        cached["lifecycle_changes"] = record_scan_outcome(
            workspace_id, None, list(cached.get("failures") or []), locked, confirm_new=False)
        cached["fix_candidates"] = fix_candidates(workspace_id)
    except Exception:
        logging.getLogger(__name__).warning("finding lifecycle refresh failed", exc_info=True)


# Agents that answer for a whole list of findings in one call get at most this many at a time: with no cap on
# findings (B-028 phase 0) one call over dozens of them would run out of output tokens and silently lose items.
AGENT_CHUNK = 10
# One remediation call is made per finding; beyond this many per scan the rest get a placeholder (spend guard).
MAX_REMEDIATION_PLANS = 30


def _chunks(n: int):
    return [(s, min(s + AGENT_CHUNK, n)) for s in range(0, n, AGENT_CHUNK)] or [(0, 0)]


def _assess(failures: list, prompt_code: str) -> tuple[list, list]:
    """Linkage reports and one control assessment per finding, asked for in chunks."""
    reports, controls = [], []
    for s, e in _chunks(len(failures)):
        group = failures[s:e]
        reports.append(run_scenario_linkage(group, prompt_code))
        got = list(run_controls_assessor(group, prompt_code))
        got += [ControlAssessment(failure_mode=f.failure_mode, controls={}, control_maturity="Unknown", gaps=["not assessed"])
                for f in group[len(got):]]
        controls += got[:len(group)]
    return reports, controls


# Demo / predictable billing: at most this many failure modes (2 + 2*N API calls).
DEFAULT_MAX_FAILURE_MODES = 7


def _has_pending_imports(workspace) -> bool:
    """Imported findings waiting for a scan (B-045) must not be answered from the cache."""
    if workspace is None:
        return False
    wid = _db.find_workspace_id(workspace.customer, workspace.project)
    return bool(wid and _db.pending_imported_findings(wid))


def _link_findings(failures, risks, code: str) -> tuple[dict, dict]:
    """The linker stage's work (B-079). Chains are advisory: an ordinary failure leaves the scan whole with chains marked failed;
    a spend stop, a cancel or a provider block (BaseException) is not caught here."""
    from core.chat import split_code_blob
    try:
        return chain_linker.link(chain_linker.nodes_from(failures, risks), split_code_blob(code),
                                 lambda prompt, max_tokens: call_llm(prompt, max_tokens=max_tokens),
                                 unit=lambda key, compute: checkpoints.resumable("linker", key, compute, chain_linker.TAG_TYPE))
    except Exception:
        logging.getLogger(__name__).warning("linker stage failed", exc_info=True)
        return chain_linker.empty("failed")


@budget.guarded("scan")      # B-063: no scan runs without a spend ceiling (the pull-request check sets its own)
def run_fmea(code: str, *, keep_partial: bool = True, **kwargs) -> dict:
    """run_fmea below, with a spend ceiling: when it is reached the findings so far come back (B-063, core/partial_result.py).
    keep_partial=False lets BudgetReached propagate (the pull-request check handles it itself)."""
    progress = ScanProgress(kwargs.pop("on_progress", None))
    try:
        return _run_fmea(code, progress=progress, **kwargs)
    except budget.BudgetReached as exc:
        if not keep_partial:
            raise
        clear_scan_context()
        return partial_result.build(exc, progress, code, kwargs.get("scope"), kwargs.get("workspace"))


def _run_fmea(
    code: str,
    *,
    max_failure_modes: int | None = DEFAULT_MAX_FAILURE_MODES,
    force_rerun: bool = False,
    workspace=None,
    progress: ScanProgress | None = None,
    scope: dict | None = None,
    batches: list[str] | None = None,
    persist: bool = True,
    discovery: str = "scenarios",
    depth: str = "full",
) -> dict:
    """
    Run the full FMEA pipeline with caching, learning, validation, and evaluation.

    max_failure_modes: None = report everything the agents find (B-028 phase 0); a number keeps the old cap.
    persist: False runs the scan without touching any record (registry, lifecycle history, scan log, caches, learning
             memory): used by the pull-request check, whose branch must not change what the default branch knows (B-012).
    batches: the code split into passes for a large repository; each is scanned on its own and the findings merged.
    discovery: 'scenarios' (the saboteur's brainstorm) or 'paths' (B-028 phase B: hunt exploit paths across components, verify
               each against the code, and score the verified ones; locked findings are not carried over in this mode).
    depth: 'full', or 'fast' (B-075, the pull-request check): surveyor, saboteur and the actuary only. Controls, root cause, the
           model part of the crypto stage, remediation plans, the validator, the judge and the linker are skipped and their
           results are placeholders ("Not assessed"), so a finding is scored but unvalidated.
    workspace: optional WorkspaceContext — scopes cache, learning, and eval history
               per customer/project.  Pass None to use global (legacy) paths.

    Call structure (after batching):
      surveyor(1) + saboteur(1) + linkage(1) + controls(1) + actuary(1)
      + sre(N) + validator(1) + llm_judge(1) = 7 + N calls total.

    On cache hit: LLM calls skipped; cached result returned instantly.
    """
    from memory.workspace_store import (
        cache_result,
        get_cached_result,
        get_learning_context,
        get_memory_stats,
        update_from_run,
    )

    # ── Cache check ────────────────────────────────────────────────────────────
    if persist and not force_rerun and discovery == "scenarios" and not _has_pending_imports(workspace):   # the cache is keyed on code only
        cached = get_cached_result(code, workspace)
        if cached is not None:
            cached["memory_stats"] = get_memory_stats(workspace)
            cached["scope"] = scope
            _refresh_lifecycle(cached, workspace)
            return cached

    fast = depth == "fast"

    # ── Reset call counter for this run ───────────────────────────────────────
    progress = progress or ScanProgress()
    reset_call_count()

    # ── Business context from workspace ───────────────────────────────────────
    biz_ctx = workspace.business_context if workspace else ""

    # ── DB workspace identity ─────────────────────────────────────────────────
    workspace_id: int | None = None
    if workspace is not None:
        workspace_id = _db.upsert_workspace(workspace)

    # ── Scenario registry: load locked scenarios for this workspace ───────────
    locked: list[dict] = get_locked_scenarios(workspace_id) if workspace_id else []
    locked_names: list[str] = expected_names(locked)         # fixed findings and fix candidates may stay out (B-031)
    # Locked findings never take a new finding's place: they do not count against the cap (ADR-019)
    cap = None if max_failure_modes is None else max_failure_modes + len(locked_names)
    locked_rpn: dict[str, dict] = {row["finding_id"]: row for row in locked}      # by finding id: two findings may share a name (B-089)

    # ── Learning context injection ─────────────────────────────────────────────
    learning_ctx = get_learning_context(workspace)

    # ── Set telemetry context (scan_id not yet known; workspace_id is enough) ──
    set_scan_context(scan_id=None, workspace_id=workspace_id)

    # ── Checkpoints (B-071): a failed or cancelled scan job resumes from what it finished, on identical inputs only ──
    if persist:
        checkpoints.begin({"code": code, "batches": batches, "model": get_model_name(), "provider": provider_for_model(get_model_name()),
                           "scope": scope, "locked": locked, "discovery": discovery, "max_failure_modes": max_failure_modes,
                           "business_context": biz_ctx, "learning": learning_ctx,
                           "imports": [(x["id"], x["status"]) for x in _db.active_imported_findings(workspace_id)] if workspace_id else []})

    # ── Core pipeline ──────────────────────────────────────────────────────────
    # Agents see numbered lines so the line numbers they cite are real (B-041); the original
    # text is what is cached, fingerprinted and stored.
    parts = list(batches) if batches and len(batches) > 1 else [code]
    found = None
    discovery_report = {"mode": "scenarios"}
    if discovery == "paths":
        from core.chat import split_code_blob
        from core.github_fetcher import file_block
        progress.enter("paths")
        files = split_code_blob("\n\n".join(parts))
        with agent_span("paths"):
            found = checkpoints.resumable("paths", "", lambda: discover_exploit_paths(files), PathDiscovery)      # B-071
        if found.packet_files:
            # one pass per packet: each finding is assessed against the code its hunt read
            parts = ["\n\n".join(file_block(p, files[p]) for p in packet) for packet in found.packet_files]
            discovery_report = {"mode": "paths", **found.counts, "uncovered": found.uncovered}
        else:
            found = None
            discovery_report = {"mode": "scenarios", "note": "no entry points, sinks or guard files found to hunt in; the brainstorm ran instead"}
    prompt_codes = [number_lines(c) for c in parts]
    multi = len(parts) > 1
    progress.record(parts=len(parts), discovery=discovery_report, workspace_id=workspace_id)

    progress.enter("surveyor")
    with agent_span("surveyor"):
        contexts = parallel.ordered_map(lambda i: checkpoints.resumable(                  # B-074, B-071: a batch is a unit
            "surveyor", f"batch:{i}", lambda: run_surveyor(prompt_codes[i], business_context=biz_ctx), SystemContext), list(range(len(prompt_codes))))
    context = merge_contexts(contexts) if multi else contexts[0]
    progress.record(context=context)

    if found is not None:
        reportable = found.reportable()
        per_batch = [paths_to_failures([p for p in reportable if found.packet_of.get(_path_key(p)) == i]) for i in range(len(parts))]
    else:
        progress.enter("saboteur")
        with agent_span("saboteur"):
            per_batch = parallel.ordered_map(lambda i: checkpoints.resumable(          # B-074: batches together, results in batch order
                "saboteur", f"batch:{i}", lambda: run_saboteur(
                    prompt_codes[i], contexts[i],
                    max_scenarios=cap,
                    learning_context=learning_ctx,
                    locked_names=locked_names if locked_names else None,
                    previous_names=previous_names(locked) or None,
                    **({"part": (i + 1, len(parts))} if multi else {}),
                ), list[FailureMode]), list(range(len(prompt_codes))))
            trace.counts(items_in=len(prompt_codes), items_out=sum(len(b) for b in per_batch))            # B-098
    failures, origin = merge_failures(per_batch) if multi else (per_batch[0], [0] * len(per_batch[0]))
    if len(failures) < sum(len(b) for b in per_batch):
        trace.event("item_dropped", stage="saboteur", reason="duplicate_of_other_batch", n=sum(len(b) for b in per_batch) - len(failures))
    if cap is not None:
        # Locked findings are never cut by the cap, wherever they sit; new findings fill the rest
        room = max_failure_modes
        keep = []
        for k, f in enumerate(failures):
            if f.failure_mode in locked_names:
                keep.append(k)
            elif room > 0:
                keep.append(k)
                room -= 1
        if len(keep) < len(failures):
            trace.event("item_dropped", stage="saboteur", reason="over_cap", n=len(failures) - len(keep))
        failures, origin = [failures[k] for k in keep], [origin[k] for k in keep]

    # Imported SARIF findings (B-045, ADR-028) join the findings, wherever the cap fell; the same stages score them
    # Every scan carries the project's active imports, not only the new ones: a finding a tool still reports must
    # stay expected, or the next scan would call it a fix candidate (B-031)
    active = _db.active_imported_findings(workspace_id) if workspace_id and persist else []
    imported_summary = {"added": 0, "merged": 0}
    if active:
        failures, added, merged = merge_imported(failures, [failure_from_stored(p["finding"]) for p in active])
        imported_summary = {"added": added, "merged": merged}
        for f in failures[len(failures) - added:]:
            where = _where(f.evidence)
            origin.append(next((i for i, c in enumerate(parts) if where and where[0] in c), 0))

    progress.record(failures=failures)
    progress.enter("controls")
    with agent_span("controls"):
        reports, controls = [], [None] * len(failures)
        groups = [[k for k, o in enumerate(origin) if o == i] for i in range(len(prompt_codes))]
        todo = [] if fast else [i for i, idx in enumerate(groups) if idx]            # B-075: the fast path assesses no controls
        assessed = parallel.ordered_map(lambda i: checkpoints.resumable(                       # B-074, B-071
            "controls", f"batch:{i}", lambda: _assess([failures[k] for k in groups[i]], prompt_codes[i]),
            tuple[list[ScenarioLinkageReport], list[ControlAssessment]]), todo)
        for i, (group_reports, group_controls) in zip(todo, assessed):
            reports += group_reports
            for k, assessment in zip(groups[i], group_controls):
                controls[k] = assessment
        trace.counts(items_in=len(failures), items_out=len(failures) if not fast else 0)
        scenario_linkage = reports[0] if len(reports) == 1 else merge_linkage(reports)
        controls = [c or ControlAssessment(failure_mode=f.failure_mode, controls={}, control_maturity="Not assessed", gaps=["not assessed"])
                    for f, c in zip(failures, controls)]

    # Root cause (B-029): where each finding's lasting fix lives; the preventive agent is shaped by it. It runs before the
    # actuary because it needs only the findings and controls, and so that an imported finding that repeats one of
    # ours (same CWE, same place) is dropped before it is scored (B-045).
    progress.record(controls=controls, scenario_linkage=scenario_linkage)
    progress.enter("root_cause")
    with agent_span("root_cause"):
        root_causes = []
        for s_, e_ in _chunks(len(failures)):
            root_causes += [RootCause(failure_mode=f.failure_mode) for f in failures[s_:e_]] if fast else checkpoints.resumable(
                "root_cause", f"chunk:{s_}", lambda: run_root_cause_analyst(failures[s_:e_], controls[s_:e_]), list[RootCause])
    failures = [f.model_copy(update={"cwe": rc.cwe}) if f.cwe == "unmapped" and rc.cwe != "unmapped" else f
                for f, rc in zip(failures, root_causes)]      # our own findings get the analyst's CWE (B-045)
    if any(f.source != "fmea" for f in failures):
        failures, kept, dropped = merge_by_place(failures)
        controls, root_causes = [controls[k] for k in kept], [root_causes[k] for k in kept]
        if dropped:
            trace.event("item_dropped", stage="root_cause", reason="merged_by_place", n=dropped)
        imported_summary = {"added": imported_summary["added"] - dropped, "merged": imported_summary["merged"] + dropped}
    domains = {rc.failure_mode: rc.primary for rc in root_causes if rc.primary != "unclassified"}

    progress.enter("crypto")
    with agent_span("crypto"):
        crypto_extra = {} if fast else checkpoints.resumable("crypto", "", lambda: crypto_stage.run(code, scope), dict)             # B-080 phase 2: model context and vulnerability lookup; the inventory is built below
    progress.record(crypto_extra=crypto_extra)

    # Finding ids (B-061, B-089): each finding takes its registry row's id before scoring, so locked scores pair by id, not
    # name, and a finding matched by its code quote takes the row's canonical name. An id a model wrote is never trusted.
    fids = match_finding_ids(workspace_id or 0, [(f.failure_mode, finding_identity(f.evidence), "") for f in failures], locked)
    for k, fid in enumerate(fids):
        row = next((r for r in locked if r["finding_id"] == fid), None)
        failures[k] = failures[k].model_copy(update={"finding_id": fid, **({"failure_mode": row["failure_mode"]} if row else {})})
    for f in failures:                                              # B-098: where each finding came from, and B-072's citation check
        trace.event("item_created", stage="paths" if found is not None else "saboteur", finding_id=f.finding_id,
                    locked=int(f.finding_id in locked_rpn), imported=int(f.source != "fmea"))
    from core.chat import split_code_blob as _split_blob
    trace.check_citations(failures, _split_blob(code))

    # Single batched actuary call — locked scenarios short-circuit (no LLM call)
    progress.record(failures=failures, controls=controls, root_causes=root_causes)
    progress.enter("actuary")
    with agent_span("actuary"):
        risks = []
        for s_, e_ in _chunks(len(failures)):
            risks += checkpoints.resumable("actuary", f"chunk:{s_}", lambda: score_all_failures(
                failures[s_:e_], controls[s_:e_], context,
                business_context=biz_ctx,
                locked_rpn=locked_rpn if locked_rpn else None,
            ), list[RiskScore])
        trace.counts(items_in=len(failures), items_out=len(risks))
    for f, r in zip(failures, risks):
        trace.event("score_set", stage="actuary", finding_id=f.finding_id, severity=r.severity, occurrence=r.occurrence,
                    detection=r.detection, rpn=r.rpn, locked=int(f.finding_id in locked_rpn))

    # Per-failure SRE (complex plans benefit from focused attention)
    progress.record(risks=risks)
    progress.enter("sre")
    with agent_span("sre"):
        by_risk = sorted(range(len(risks)), key=lambda k: -risks[k].rpn)
        planned = set() if fast else set(by_risk[:MAX_REMEDIATION_PLANS])             # B-075: no remediation plans on the fast path
        remediations = [
            checkpoints.resumable("sre", f"finding:{k}", lambda: run_sre_agent(f, c, r, domain=domains.get(f.failure_mode)), RemediationPlan)
            if k in planned else RemediationPlan(
                failure_mode=f.failure_mode,
                fixes=["Not generated on the pull-request fast path." if fast else
                       f"Not generated: the limit of {MAX_REMEDIATION_PLANS} remediation plans per scan was reached "
                       "(highest risk first). Ask in the results chat or rescan."])
            for k, (f, c, r) in enumerate(zip(failures, controls, risks))
        ]
        skipped_plans = [] if fast else [failures[k].failure_mode for k in range(len(failures)) if k not in planned]
        trace.counts(items_in=len(failures), items_out=len(planned))

    # ── Validator (single batched call) ────────────────────────────────────────
    progress.record(remediations=remediations)
    progress.enter("validator")
    with agent_span("validator"):
        validations = []
        for s_, e_ in _chunks(len(failures)):
            validations += [ValidationResult(failure_mode=f.failure_mode) for f in failures[s_:e_]] if fast else checkpoints.resumable(
                "validator", f"chunk:{s_}", lambda: run_validator(failures[s_:e_], risks[s_:e_]), list[ValidationResult])
        trace.counts(items_in=len(failures), items_out=0 if fast else len(validations))

    # Apply validated score adjustments — locked scenarios are exempt.
    # The validator is an LLM agent and is non-deterministic; applying its
    # adjustments on top of a locked score would break RPN determinism on rescan.
    # Locked scenarios were already validated on their first run; skip them here.
    for i, (risk, validation) in enumerate(zip(risks, validations)):
        if failures[i].finding_id in locked_rpn:
            continue  # score is locked — validator cannot override it
        risks[i] = apply_validation(risk, validation)
        if risks[i].rpn != risk.rpn or (risks[i].severity, risks[i].occurrence, risks[i].detection) != (risk.severity, risk.occurrence, risk.detection):
            trace.event("score_adjusted", stage="validator", finding_id=failures[i].finding_id, severity=risks[i].severity,
                        occurrence=risks[i].occurrence, detection=risks[i].detection, rpn=risks[i].rpn, from_severity=risk.severity,
                        from_occurrence=risk.occurrence, from_detection=risk.detection, from_rpn=risk.rpn, delta_rpn=risks[i].rpn - risk.rpn)

    # ── Semantic deduplication: fix any LLM renames despite constraint ────────
    if locked and workspace_id:
        claimed = {f.finding_id for f in failures if f.finding_id in locked_rpn}     # one finding, one result
        for i, (f, r) in enumerate(zip(failures, risks)):
            if f.finding_id not in locked_rpn:
                match = find_by_identity(f, locked) or find_matching_scenario(f.failure_mode, list(f.attack_chain), locked)
                if match and match["finding_id"] not in claimed:
                    canonical = match["failure_mode"]
                    claimed.add(match["finding_id"])
                    failures[i] = f.model_copy(update={"failure_mode": canonical, "finding_id": match["finding_id"]})
                    m_s, m_o, m_d = match["severity"], match["occurrence"], match["detection"]
                    priority, reason = priority_for(m_s, m_o, m_d)
                    risks[i] = r.model_copy(update={
                        "failure_mode": canonical,
                        "severity": m_s,
                        "occurrence": m_o,
                        "detection": m_d,
                        "rpn": m_s * m_o * m_d,
                        "priority": priority,
                        "priority_reason": reason,
                    })

    # A finding renamed to its locked canonical name keeps its root cause: align by position, not by the old name
    root_causes = [rc.model_copy(update={"failure_mode": f.failure_mode}) for rc, f in zip(root_causes, failures)]
    # The same goes for controls, fix plans and validations: the interface pairs them with the finding by name
    def _named_like(items):
        if len(items) != len(failures):
            logging.getLogger(__name__).warning("per-finding results (%d) and findings (%d) differ in number; names left as they are", len(items), len(failures))
            return items
        return [i.model_copy(update={"failure_mode": f.failure_mode}) for i, f in zip(items, failures)]
    controls, remediations, validations = _named_like(controls), _named_like(remediations), _named_like(validations)
    domains = {rc.failure_mode: rc.primary for rc in root_causes if rc.primary != "unclassified"}

    # ── Finding ids (B-061, ADR-041): names are final now; each finding takes its registry row's id or gets a new one ──
    # (an id a model wrote into its answer is never trusted: ids are blanked first)
    per_finding = {"failures": failures, "controls": controls, "risks": risks, "root_causes": root_causes,
                   "remediations": remediations, "validations": validations, "scenario_linkage": scenario_linkage}
    for items in [v for k, v in per_finding.items() if k not in ("failures", "scenario_linkage")] + [scenario_linkage.explanations]:
        for item in items:
            item.finding_id = ""
    ensure_finding_ids(workspace_id or 0, per_finding, locked)
    locked_ids = {row["finding_id"] for row in locked}

    # ── Track genuinely new scenarios (after dedup) ────────────────────────────
    new_scenario_names = [
        f.failure_mode for f in failures if f.finding_id not in locked_ids
    ]

    # ── Rule-based evaluation (zero LLM calls) ─────────────────────────────────
    evaluation = evaluate_pipeline(
        context=context,
        failures=failures,
        controls=controls,
        risks=risks,
        remediations=remediations,
        validations=validations,
        llm_calls=get_call_count(),
    )

    # ── LLM-as-judge (single batched call) ────────────────────────────────────
    progress.record(failures=failures, controls=controls, risks=risks, root_causes=root_causes, remediations=remediations,
                    validations=validations, scenario_linkage=scenario_linkage)
    progress.enter("llm_judge", announce=False)
    with agent_span("llm_judge"):
        # The judge rates the run as a whole from a sample: the highest-risk findings, at most one chunk
        top = sorted(range(len(risks)), key=lambda k: -risks[k].rpn)[:AGENT_CHUNK] if len(risks) > AGENT_CHUNK else None
        judge_verdicts = [] if fast else checkpoints.resumable("llm_judge", "", lambda: (       # B-071
            run_llm_judge(failures, risks, validations, remediations) if top is None else run_llm_judge(
                [failures[k] for k in sorted(top)], [risks[k] for k in sorted(top)],
                [validations[k] for k in sorted(top)], [remediations[k] for k in sorted(top)])), list[JudgeVerdict])
    progress.record(judge_verdicts=judge_verdicts)
    agent_scores.record_scan(evaluation, judge_verdicts)                          # B-098 phase 2: kept per agent with the model and prompt digest

    # ── Exploit chains (B-079, ADR-037): one model call per chunk of findings tags them, the rest is deterministic ──────────
    progress.enter("linker")
    with agent_span("linker"):
        chains, chains_stats = chain_linker.empty("skipped") if fast else _link_findings(failures, risks, code)
    progress.record(chains=chains, chains_stats=chains_stats)
    for reason, key in (("unevidenced_edge", "rejected_by_verifier"), ("over_cap", "rejected_by_caps"), ("failed_schema", "rejected_output")):
        if chains_stats.get(key):
            trace.event("rejected", stage="linker", reason=reason, n=int(chains_stats[key]))

    # ── Eval persistence + drift detection ────────────────────────────────────
    drift_alerts = []
    if persist:
        eval_store.append_eval(evaluation, workspace)
        drift_alerts = eval_store.detect_drift(workspace)

    # ── Fingerprint ────────────────────────────────────────────────────────────
    from memory.workspace_store import _fingerprint
    fingerprint = _fingerprint(code)

    # ── End-of-scan commit (B-060, ADR-042): the registry, the scan row, imported-finding marks, the eval and the lifecycle
    # are one transaction. Any failure rolls all of it back and fails the scan, naming the write.
    db_scan_id: int | None = None
    lifecycle_changes: dict = {}
    pending_fixes: list[dict] = []
    if workspace_id and persist:
        progress.enter("registry")
        prepared = prepare_registration(failures, locked)          # the embeddings are model calls: made before the transaction opens
        step = "registry"
        try:
            with _db.transaction():
                register_new_scenarios(workspace_id, fingerprint, failures, risks, locked, prepared=prepared)
                step = "scan row"
                import json as _json
                db_scan_id = _db.save_scan(
                    workspace_id, fingerprint,
                    _json.dumps({"fingerprint": fingerprint}, default=str),
                    get_call_count(),
                    0.0,
                )
                run_id = get_run_id()      # agent spans written before save_scan() are linked to this scan row
                if run_id:
                    _db.backfill_telemetry_scan_id(run_id, db_scan_id)
                step = "imported findings"
                _db.mark_imported_used([x["id"] for x in active if x["status"] == "pending"], db_scan_id)
                step = "eval"
                _db.save_eval(workspace_id, db_scan_id, evaluation.__dict__)
                step = "lifecycle"
                lifecycle_changes = ({} if discovery == "paths"      # locked findings were not part of this scan: do not call them 'not seen'
                                     else record_scan_outcome(workspace_id, db_scan_id, failures, locked))
                pending_fixes = fix_candidates(workspace_id)
        except Exception as exc:
            db_scan_id, lifecycle_changes, pending_fixes = None, {}, []
            raise ScanCommitError(step, exc) from exc

    # ── Learning memory update: a file, so after the commit; a failure is logged, not a rollback ──────────────
    if persist:
        try:
            update_from_run(failures, risks, workspace, domains=domains)
        except Exception:
            logging.getLogger(__name__).warning("learning memory update failed", exc_info=True)

    progress.enter("eval")

    # ── Assemble result ────────────────────────────────────────────────────────
    result = {
        "context": context,
        "failures": failures,
        "controls": controls,
        "risks": risks,
        "root_causes": root_causes,      # B-029
        "imported": imported_summary,    # B-045: SARIF findings added to, and merged into, this scan
        "remediations": remediations,
        "scenario_linkage": scenario_linkage,
        "validations": validations,
        "evaluation": evaluation,
        "judge_verdicts": judge_verdicts,
        "drift_alerts": drift_alerts,
        "workspace": workspace,
        "workspace_id": workspace_id,
        "db_scan_id": db_scan_id,
        "fingerprint": fingerprint,
        "from_cache": False,
        "registry_locked": bool(locked),
        "new_scenarios": new_scenario_names,
        "lifecycle_changes": lifecycle_changes,   # B-031: what this scan changed (new, regressed, fix candidates)
        "fix_candidates": pending_fixes,           # B-031: findings waiting for a person to confirm they are fixed
        "scope": scope,                    # B-033: what was examined and what was not
        "batches": len(parts),             # B-028 phase 0: passes over the code
        "discovery": discovery_report,     # B-028 phase B: how the findings were found, what was verified, what was not hunted
        "chains": chains,                  # B-079: exploit chains over the findings, stored with the scan result and snapshot (ADR-037)
        "chains_stats": chains_stats,      # B-079: candidate pairs considered, matched, rejected by the verifier, by the caps, answers rejected
        "crypto_inventory": crypto_scan.scan_for_pipeline(code, scope, workspace_id, persist, crypto_extra),   # B-080 phase 1: deterministic, no model
        "model_replies_cut": get_salvage_count(),   # B-046: model answers used only in part; findings after the break were lost
        "model": get_model_name(),         # B-040: the model that produced this result (never switched silently)
        "provider": provider_for_model(get_model_name()),
        "remediation_limit": {"limit": MAX_REMEDIATION_PLANS, "skipped": skipped_plans},   # spend guard (placeholders)
    }

    # Cache for next run (JSON file cache for fast repeated loads)
    if persist and discovery == "scenarios":
        cache_result(code, result, workspace)

    result["memory_stats"] = get_memory_stats(workspace)
    clear_scan_context()
    return result
