"""
core/agent_eval.py — B-098 phase 2 (ADR-045): the fixture eval runner. Per-agent scores on labelled fixtures.

A fixture knows how to score itself two ways: `replay` (free: it scores a recording, so the same recording gives the same numbers and a
changed recording changes them) and `live` (it asks the real model, so a prompt or model change shows). The runner:
- replay: scores every fixture, stores one eval run and one score row per agent each, and can compare two runs per agent.
- live: refuses to start without a ceiling, never goes above the platform's hard scan limit, runs all fixtures under one spend
  tracker and stops at the ceiling (the fixtures after it are reported as not run). Manual only: nothing here schedules a run.
- split (ADR-032): from SPLIT_FROM fixtures on, every fixture must be tagged `dev` or `held_out`; the gate numbers come from the
  held-out ones only. With fewer, the tag is recorded and the gate uses all of them.
The judge model's scores never enter the gate (see memory/agent_score_store.gate_scores).
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Callable

from core import agent_scores, budget
from memory import agent_score_store as store

SPLIT_FROM = 10
SPLITS = ("dev", "held_out")


class EvalRefused(RuntimeError):
    """The run was not started, and the message says why."""


@dataclass
class Fixture:
    name: str
    split: str                                     # 'dev' or 'held_out'
    kind: str                                      # 'synthetic' or 'seeded' or 'real'
    model: str                                     # the model that produced the recording ('canned' for a scripted answer)
    recording: str                                 # which recording replay scores
    replay: Callable[[], dict]                     # -> {agent: {metric: number}}
    live: Callable[[], dict] | None = None         # -> {agent: {metric: number}}, asks the real model


def agent_score(metrics: dict) -> float | None:
    values = [v for v in metrics.values() if v is not None]
    return round(statistics.mean(values), 4) if values else None


def _check_split(fixtures: list[Fixture]) -> bool:
    enforced = len(fixtures) >= SPLIT_FROM
    if enforced:
        bad = [f.name for f in fixtures if f.split not in SPLITS]
        if bad:
            raise EvalRefused(f"With {len(fixtures)} fixtures every one must be tagged dev or held_out (ADR-032); not tagged: {', '.join(bad)}.")
    return enforced


def _who(model: str) -> dict:
    from core.checkpoints import prompt_version
    from core.providers import provider_for_model
    return {"model": model, "provider": provider_for_model(model) if model != "canned" else "canned", "prompt_version": prompt_version()}


def _store(f: Fixture, mode: str, status: str, scores: dict, cost: float, model: str) -> int:
    who = _who(model)
    eval_run = store.add_eval_run(f.name, mode, f.split, status, who["model"], who["provider"], who["prompt_version"], f.recording, scores, cost)
    store.add_scores([agent_scores.row(agent, "fixture", agent_score(m), m, eval_run_id=eval_run, **who) for agent, m in scores.items()])
    return eval_run


def run(fixtures: list[Fixture], *, mode: str = "replay", max_usd: float | None = None, live_model: str | None = None) -> dict:
    """Score the fixtures. Returns {"mode", "runs": [{fixture, split, status, scores, eval_run}], "gate": {agent: mean}, "split_enforced", "ceiling_usd"}."""
    if mode not in ("replay", "live"):
        raise EvalRefused("mode is replay or live")
    enforced = _check_split(fixtures)
    runs, ceiling = [], None
    if mode == "replay":
        for f in fixtures:
            scores = f.replay()
            runs.append({"fixture": f.name, "split": f.split, "status": "ok", "scores": scores, "eval_run": _store(f, mode, "ok", scores, 0.0, f.model)})
    else:
        if not max_usd or max_usd <= 0:
            raise EvalRefused("A live eval run needs a per-run spend ceiling (--max-usd); it was not started.")
        if live_model is None:
            raise EvalRefused("A live eval run names the model it measures.")
        hard = budget.hard_ceiling("scan")                                  # the platform key's hard limit applies to evals too (ADR-044)
        ceiling = min(max_usd, hard) if hard else max_usd
        stopped = False
        with budget.spend_limit(ceiling) as tracker:
            for f in fixtures:
                if stopped or f.live is None:
                    runs.append({"fixture": f.name, "split": f.split, "status": "not_run", "scores": {}, "eval_run": None})
                    continue
                before = tracker.spent_usd
                try:
                    scores, status = f.live(), "ok"
                except budget.BudgetReached:
                    scores, status, stopped = {}, "stopped_at_ceiling", True
                cost = round(tracker.spent_usd - before, 4)
                runs.append({"fixture": f.name, "split": f.split, "status": status, "scores": scores, "cost_usd": cost,
                             "eval_run": _store(f, mode, status, scores, cost, live_model)})
    return {"mode": mode, "runs": runs, "split_enforced": enforced, "ceiling_usd": ceiling, "gate": gate(runs, enforced)}


def gate(runs: list[dict], enforced: bool) -> dict:
    """Per agent, the mean of its scores over the fixtures a decision may rest on: the held-out ones once the split is enforced."""
    pool = [r for r in runs if r["status"] == "ok" and (r["split"] == "held_out" or not enforced)]
    by_agent: dict[str, list[float]] = {}
    for r in pool:
        for agent, metrics in r["scores"].items():
            value = agent_score(metrics)
            if value is not None:
                by_agent.setdefault(agent, []).append(value)
    return {agent: round(statistics.mean(v), 4) for agent, v in by_agent.items()}


def compare(before_id: int, after_id: int) -> dict:
    """What changed per agent and metric between two runs of the same fixture (after minus before), for a prompt or model change."""
    a, b = store.get_eval_run(before_id), store.get_eval_run(after_id)
    if a is None or b is None or a["fixture"] != b["fixture"]:
        raise EvalRefused("Two runs of the same fixture can be compared.")
    delta = {}
    for agent in sorted(set(a["scores"]) | set(b["scores"])):
        old, new = a["scores"].get(agent, {}), b["scores"].get(agent, {})
        metrics = {m: round(new[m] - old[m], 4) for m in sorted(set(old) & set(new)) if old[m] is not None and new[m] is not None}
        delta[agent] = {"metrics": metrics, "score": None if agent_score(new) is None or agent_score(old) is None else round(agent_score(new) - agent_score(old), 4)}
    return {"fixture": a["fixture"], "before": {"id": before_id, "model": a["model"], "prompt_version": a["prompt_version"], "recording": a["recording"]},
            "after": {"id": after_id, "model": b["model"], "prompt_version": b["prompt_version"], "recording": b["recording"]}, "delta": delta}
