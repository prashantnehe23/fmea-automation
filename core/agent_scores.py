"""
core/agent_scores.py — B-098 phase 2 (ADR-045): keep what the evaluators say about each agent, per scan, with the model and the
prompt-version digest it ran with, so scores can be compared across versions.

Rule scores (agents/evaluator.py, no model) are the dependable ones. The judge model's verdicts are stored too, marked `judge`, and are
advisory only: `memory.agent_score_store.gate_scores` never returns them. Only numbers and booleans are stored; the judge's commentary
(model text) and the rule evaluator's issue texts (which can quote findings) are not.
"""

from __future__ import annotations

import logging
import re

from memory import agent_score_store as store

_log = logging.getLogger(__name__)
SOURCES = frozenset({"rule", "judge", "fixture"})
_KEY = re.compile(r"^[a-z][a-z_]{0,39}$")


class ScoreRejected(ValueError):
    """Something other than a number or a flag under a plain name was offered as a score detail."""


def clean_detail(detail: dict) -> dict:
    out = {}
    for key, value in detail.items():
        if not _KEY.match(str(key)) or isinstance(value, str) or value is None or not isinstance(value, (bool, int, float)):
            raise ScoreRejected(f"{key!r} is not a number or a flag under a plain name")
        out[key] = round(value, 4) if isinstance(value, float) else value
    return out


def row(agent: str, source: str, score: float | None, detail: dict, **identity) -> dict:
    if source not in SOURCES or not _KEY.match(agent):
        raise ScoreRejected(f"unknown source or agent name {source!r}/{agent!r}")
    return {"agent": agent, "source": source, "score": None if score is None else round(float(score), 4), "detail": clean_detail(detail), **identity}


def record_scan(evaluation, verdicts) -> None:
    """The rule scores and the judge's verdicts of the scan now running (called by the pipeline after the judge). Best effort."""
    try:
        from core import trace
        state = trace._state()
        if state is None:
            return
        from core.checkpoints import prompt_version
        from core.providers import provider_for_model
        who = dict(run_id=state.run_id, job_id=state.job_id, workspace_id=state.workspace_id, model=state.model,
                   provider=provider_for_model(state.model), prompt_version=prompt_version())
        candidates = [(e.agent, "rule", e.score, {"passed": bool(e.passed), "issues": len(e.issues), "warnings": len(e.warnings)}) for e in evaluation.agents]
        candidates += [(v.agent, "judge", v.overall, {"reasoning_quality": v.reasoning_quality, "specificity": v.specificity,
                                                      "calibration": v.calibration}) for v in verdicts or []]
        rows, rejected = [], 0
        for agent, source, score, detail in candidates:                       # one refused score does not cost the scan its others
            try:
                rows.append(row(agent, source, score, detail, **who))
            except ScoreRejected:
                rejected += 1
        if rejected:
            trace.event("warning", stage="eval", reason="score_rejected", n=rejected)
        store.add_scores(rows)
    except Exception:
        _log.warning("agent scores not stored", exc_info=True)
