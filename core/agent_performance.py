"""
core/agent_performance.py — B-098 phase 3 (ADR-045): how each agent performs over time, from what the scans recorded.

Per agent and per (model, prompt version): scans, time, cost, repair and truncation rates, warnings, and the scores (the rule
evaluator's and the fixtures'; the judge model's are shown, labelled advisory, and never raise a flag). A drop in the rule or
fixture score between one version and the next of at least `agent_regression_drop` (0.10) is flagged. Outcome rates (B-068) are added per version when people have decided findings or fixes.
"""

from __future__ import annotations

import statistics
from datetime import datetime, timedelta

from core import outcomes
from core.settings import get_setting
from memory import agent_score_store, outcome_store, trace_store

STAGE_AGENT = {"controls": "controls_assessor", "sre": "sre_agent"}          # span stage -> the name the evaluator scores by


def _mean(values: list) -> float | None:
    values = [v for v in values if v is not None]
    return round(statistics.mean(values), 4) if values else None


def performance(agent: str | None = None, model: str | None = None, days: int = 90) -> dict:
    since = (datetime.now() - timedelta(days=days)).isoformat()
    spans = trace_store._read("SELECT run_id, stage, model, prompt_version, started_at, duration_ms, cost_usd, repairs, truncated, status, from_checkpoint"
                              " FROM trace_spans WHERE started_at >= ? ORDER BY id", (since,))
    warned = {(r["run_id"], r["stage"]): r["n"] for r in trace_store._read(
        "SELECT run_id, stage, COUNT(*) AS n FROM trace_events WHERE kind='warning' AND ts >= ? GROUP BY run_id, stage", (since,))}
    scores = agent_score_store._read("SELECT agent, source, model, prompt_version, score, created_at FROM agent_scores WHERE created_at >= ? AND score IS NOT NULL ORDER BY id", (since,))
    groups: dict[tuple, dict] = {}

    def group(a, m, p):
        return groups.setdefault((a, m, p), {"agent": a, "model": m, "prompt_version": p, "first": None, "last": None, "spans": [], "scores": {"rule": [], "judge": [], "fixture": []}})

    for s in spans:
        a = STAGE_AGENT.get(s["stage"], s["stage"])
        if agent and a != agent or model and s["model"] != model:
            continue
        g = group(a, s["model"], s["prompt_version"])
        g["spans"].append({**s, "warnings": warned.get((s["run_id"], s["stage"]), 0)})
        g["first"] = min(filter(None, [g["first"], s["started_at"]]))
        g["last"] = max(filter(None, [g["last"], s["started_at"]]))
    for r in scores:
        if agent and r["agent"] != agent or model and r["model"] != model:
            continue
        g = group(r["agent"], r["model"], r["prompt_version"])
        g["scores"][r["source"]].append(r)
        g["first"] = min(filter(None, [g["first"], r["created_at"]]))
        g["last"] = max(filter(None, [g["last"], r["created_at"]]))
    by_agent: dict[str, list[dict]] = {}
    for g in groups.values():
        own = [s for s in g["spans"] if s["status"] == "ok" and not s["from_checkpoint"]]
        n = len(own)
        by_agent.setdefault(g["agent"], []).append({
            "model": g["model"], "prompt_version": g["prompt_version"], "first": g["first"], "last": g["last"], "scans": n,
            "duration_ms": _mean([s["duration_ms"] for s in own]), "cost_usd": _mean([s["cost_usd"] for s in own]),
            "repair_rate": round(sum(1 for s in own if s["repairs"]) / n, 4) if n else None,
            "truncation_rate": round(sum(1 for s in own if s["truncated"]) / n, 4) if n else None,
            "warnings": sum(s["warnings"] for s in own),
            "rule_score": _mean([r["score"] for r in g["scores"]["rule"]]), "n_rule": len(g["scores"]["rule"]),
            "fixture_score": _mean([r["score"] for r in g["scores"]["fixture"]]), "n_fixture": len(g["scores"]["fixture"]),
            "judge_score": _mean([r["score"] for r in g["scores"]["judge"]]),
        })
    drop = float(get_setting("agent_regression_drop") or 0.10)
    accepted = outcomes.by_agent(outcome_store.events(None, days))                      # B-068: what people decided, per agent, model and prompt version
    by_key = {(STAGE_AGENT.get(o["agent"], o["agent"]), o["model"], o["prompt_version"]): o for o in accepted}
    for name, versions in by_agent.items():
        for v in versions:
            o = by_key.get((name, v["model"], v["prompt_version"]))
            v["triage"], v["fix"] = (o["triage"], o["fix"]) if o else (None, None)
    agents = []
    for name, versions in sorted(by_agent.items()):
        versions.sort(key=lambda v: v["first"] or "")
        days_ = {}
        for r in (r for r in scores if r["agent"] == name and r["source"] == "rule" and (not model or r["model"] == model)):
            days_.setdefault(r["created_at"][:10], []).append(r["score"])
        agents.append({"agent": name, "versions": versions, "regression": _regression(versions, drop),
                       "trend": [{"day": d, "rule_score": _mean(v), "n": len(v)} for d, v in sorted(days_.items())]})
    return {"days": days, "drop_threshold": drop, "agents": agents, "judge_is_advisory": True, "outcomes": accepted}


def _regression(versions: list[dict], drop: float) -> dict | None:
    """The newest version against the one before it that has the same kind of score; the judge never counts."""
    if len(versions) < 2:
        return None
    new = versions[-1]
    for key, label in (("rule_score", "rule"), ("fixture_score", "fixture")):
        if new[key] is None:
            continue
        before = next((v for v in reversed(versions[:-1]) if v[key] is not None), None)
        if before is not None and before[key] - new[key] >= drop:
            return {"score": label, "from": before[key], "to": new[key], "drop": round(before[key] - new[key], 4),
                    "from_version": {"model": before["model"], "prompt_version": before["prompt_version"]},
                    "to_version": {"model": new["model"], "prompt_version": new["prompt_version"]}}
    return None
