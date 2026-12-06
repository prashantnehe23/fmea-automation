"""
core/outcomes.py — B-068 (ADR-046): what people decided about the findings, and the metrics read from it.

Signals are a closed list. `human` signals are decisions by a signed-in person; `automated` ones are lifecycle rules of a scan and are
stored but never counted. The metrics measure the agents, not people: per project, and per agent, model and prompt version across the
organisation. There is no per-person view and no ranking; the username is stored for audit only.
"""

from __future__ import annotations

MIN_DECIDED = 5                       # below this many decided findings (or fixes) a rate is not shown
POSITIVE_TRIAGE = ("confirmed_real", "risk_accepted", "fixed_by_person")
NEGATIVE_TRIAGE = ("dismissed_not_real",)
SIGNALS = {                           # signal -> (polarity, source)
    "confirmed_real": ("positive", "human"), "risk_accepted": ("positive", "human"), "fixed_by_person": ("positive", "human"),
    "dismissed_not_real": ("negative", "human"),
    "score_raised": ("negative", "human"), "score_lowered": ("negative", "human"), "score_kept": ("positive", "human"),
    "fix_accepted": ("positive", "human"), "fix_edited": ("positive", "human"), "fix_rejected": ("negative", "human"),
    "proposal_applied": ("positive", "human"), "proposal_dismissed": ("negative", "human"),
    "not_reproduced": ("neutral", "automated"), "reappeared": ("neutral", "automated"),
}
STATE_SIGNAL = {"confirmed": "confirmed_real", "accepted": "risk_accepted", "fixed": "fixed_by_person", "dismissed": "dismissed_not_real"}
NUMBER_KEYS = frozenset({"severity", "occurrence", "detection", "rpn", "from_severity", "from_occurrence", "from_detection", "from_rpn", "proposal_id"})


def detail(**numbers) -> dict:
    """Numbers only, under the listed keys."""
    bad = [k for k, v in numbers.items() if k not in NUMBER_KEYS or isinstance(v, bool) or not isinstance(v, (int, float))]
    if bad:
        raise ValueError(f"not allowed in an outcome detail: {bad}")
    return numbers


def lifecycle_signal(from_state: str | None, to_state: str, actor: str | None) -> str | None:
    """The signal a lifecycle change carries, or None when it is not a decision about the finding. A person's change to confirmed,
    accepted, fixed or dismissed is a human signal; a scan's move to fix_candidate, or back from fix_candidate or fixed, is automated."""
    if actor:
        return STATE_SIGNAL.get(to_state)
    if to_state == "fix_candidate":
        return "not_reproduced"
    if from_state in ("fix_candidate", "fixed") and to_state in ("confirmed", "regressed"):
        return "reappeared"
    return None


def _latest_per_finding(events: list[dict], signals: tuple) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for e in events:                                     # events are oldest first: the later decision replaces the earlier one
        if e["signal"] in signals:
            out[e["finding_id"]] = e
    return out


def _rate(accepted: int, decided: int) -> dict:
    return {"accepted": accepted, "decided": decided, "rate": round(accepted / decided, 4) if decided >= MIN_DECIDED else None,
            "too_few": decided < MIN_DECIDED}


def metrics(events: list[dict]) -> dict:
    """Triage acceptance, score agreement and fix acceptance over the given events (already limited to a project and a window)."""
    triage = _latest_per_finding(events, POSITIVE_TRIAGE + NEGATIVE_TRIAGE)
    accepted = sum(1 for e in triage.values() if e["signal"] in POSITIVE_TRIAGE)
    scores = _latest_per_finding(events, ("score_raised", "score_lowered", "score_kept"))
    agree = 0
    for e in scores.values():
        d = e["detail"]
        steps = [abs(d.get(k, 0) - d.get("from_" + k, 0)) for k in ("severity", "occurrence", "detection")]
        agree += e["signal"] in ("score_kept", "score_lowered") and max(steps) <= 1
    fixes = [e for e in events if e["signal"] in ("fix_accepted", "fix_edited", "fix_rejected")]
    return {"triage": _rate(accepted, len(triage)), "score_agreement": _rate(agree, len(scores)),
            "fix": _rate(sum(1 for e in fixes if e["signal"] != "fix_rejected"), len(fixes))}


def by_agent(events: list[dict]) -> list[dict]:
    """The same triage and fix acceptance per agent, model and prompt version across the events given."""
    groups: dict[tuple, list[dict]] = {}
    for e in events:
        if e["source"] == "human" and e["agent"]:
            groups.setdefault((e["agent"], e["model"], e["prompt_version"]), []).append(e)
    return [{"agent": a, "model": m, "prompt_version": p, **{k: v for k, v in metrics(evs).items() if k != "score_agreement"}}
            for (a, m, p), evs in sorted(groups.items(), key=lambda kv: tuple(str(x) for x in kv[0]))]
