"""
core/budget.py — B-012: a USD limit for one piece of work (a pull-request check).

Inside `spend_limit(usd)` every model call adds its cost to a tracker. Once the limit is reached the call
that crossed it raises BudgetReached, and no further call is started. So the limit can be exceeded by
at most the one call in flight when it was reached, never by a second one.
"""

from __future__ import annotations

import contextvars
import functools
import os
import threading
import time
from contextlib import contextmanager

from core.costs import compute_cost


class BudgetReached(BaseException):
    """The spend limit was reached; the work stops and says so.

    A BaseException on purpose: agents catch Exception to fall back when a model call fails, and a fallback
    after the budget is gone would keep spending and hide the stop."""


class Tracker:
    def __init__(self, limit_usd: float, seconds: float | None = None):
        self.limit_usd = limit_usd
        self.spent_usd = 0.0
        self.reached = False
        self.seconds = seconds                                  # B-075: wall-clock budget; no new call starts after it
        self.deadline = time.monotonic() + seconds if seconds else None
        self.timed_out = False


_tracker: contextvars.ContextVar[Tracker | None] = contextvars.ContextVar("fmea_spend_limit", default=None)


@contextmanager
def spend_limit(usd: float, seconds: float | None = None):
    tracker = Tracker(usd, seconds)
    token = _tracker.set(tracker)
    try:
        yield tracker
    finally:
        _tracker.reset(token)


_lock = threading.Lock()      # the two remediation agents record from separate threads


def check_before_call() -> None:
    tracker = _tracker.get()
    if tracker is not None and not tracker.reached and tracker.deadline is not None and time.monotonic() >= tracker.deadline:
        tracker.reached = tracker.timed_out = True              # the call in flight finishes; none starts after the deadline
    if tracker is not None and tracker.timed_out:
        raise BudgetReached(f"The time budget of {tracker.seconds:.0f} seconds was reached.")
    if tracker is not None and tracker.reached:
        raise BudgetReached(f"The spend limit of ${tracker.limit_usd:.2f} was reached.")


def record(model: str, prompt_tokens: int, completion_tokens: int) -> None:
    tracker = _tracker.get()
    if tracker is None:
        return
    with _lock:
        tracker.spent_usd += compute_cost(model, prompt_tokens, completion_tokens)
        over = tracker.spent_usd >= tracker.limit_usd
        if over:
            tracker.reached = True
    warnings = _warnings.get()
    if warnings is not None:
        warnings.check(tracker.spent_usd, tracker.limit_usd)
    if over:
        raise BudgetReached(f"The spend limit of ${tracker.limit_usd:.2f} was reached.")


# ── B-097 (ADR-044): warnings as spend approaches the ceiling ─────────────────────────────────────────────────────
THRESHOLDS = (70, 80, 90)


class Warnings:
    """Calls *sink(percent, spent_usd, limit_usd)* once as spend first reaches each threshold of the ceiling. *base_usd* is what
    earlier attempts of the same job spent (a continued scan counts its whole spend); *seen* are thresholds already announced."""

    def __init__(self, sink, base_usd: float = 0.0, seen=()) -> None:
        self.sink, self.base_usd, self.seen = sink, base_usd, set(seen)
        self._lock = threading.Lock()

    def check(self, spent_usd: float, limit_usd: float) -> None:
        total, cap = self.base_usd + spent_usd, self.base_usd + limit_usd
        with self._lock:
            crossed = [t for t in THRESHOLDS if cap > 0 and total / cap * 100 >= t and t not in self.seen]
            self.seen.update(crossed)
        for percent in crossed:
            self.sink(percent, total, cap)


_warnings: contextvars.ContextVar[Warnings | None] = contextvars.ContextVar("fmea_spend_warnings", default=None)


@contextmanager
def warning_sink(warnings: Warnings):
    token = _warnings.set(warnings)
    try:
        yield warnings
    finally:
        _warnings.reset(token)


# ── B-097 (ADR-044): who pays for the model decides who may change a ceiling ─────────────────────────────────────
HARD_DEFAULTS = {"scan": 2.0, "request": 0.5, "day": 10.0}


def key_owner() -> str:
    """'platform' (the model is provided by us) or 'customer' (their own key: BYOK and enterprise). Set by the operator
    in the environment, so no route, setting or user can change it."""
    return "platform" if os.environ.get("FMEA_KEY_OWNER", "customer").strip().lower() == "platform" else "customer"


def hard_ceiling(kind: str) -> float | None:
    """The most a ceiling may be in platform mode (FMEA_PLATFORM_CEILING_<KIND>_USD); None with the customer's own key."""
    if key_owner() != "platform":
        return None
    try:
        value = float(os.environ.get(f"FMEA_PLATFORM_CEILING_{kind.upper()}_USD", HARD_DEFAULTS[kind]))
    except ValueError:
        return HARD_DEFAULTS[kind]
    return value if value > 0 else HARD_DEFAULTS[kind]


def effective_limit(kind: str) -> float:
    """The ceiling setting, never above the platform's hard value."""
    from core.settings import get_setting
    limit, hard = float(get_setting(f"spend_ceiling_{kind}_usd")), hard_ceiling(kind)
    return limit if hard is None else min(limit, hard)


# ── B-063: a ceiling on every kind of work ────────────────────────────────────────────────────────────────────────
# `scan` and `request` ceilings come from settings (admin-only to change). Work that already runs inside a limit (the
# pull-request check sets its own) keeps that limit: an inner ceiling never replaces an outer one.

def default_ceiling(kind: str, requested: float | None = None) -> float:
    limit = effective_limit(kind)
    return min(limit, requested) if requested is not None and requested > 0 else limit


def new_tracker(kind: str, requested: float | None = None) -> Tracker:
    return Tracker(default_ceiling(kind, requested))


@contextmanager
def using(tracker: Tracker):
    """Make *tracker* the active one for the block (set and reset in one call, so it is safe in any thread)."""
    token = _tracker.set(tracker)
    try:
        yield tracker
    finally:
        _tracker.reset(token)


@contextmanager
def ceiling(kind: str, requested: float | None = None):
    existing = _tracker.get()
    if existing is not None:
        yield existing
    else:
        with using(new_tracker(kind, requested)) as tracker:
            yield tracker


class DailyLimitReached(BudgetReached):
    """The project has used its spend for today; a new scan is refused before anything is spent."""


def day_allowance(workspace_id: int) -> float:
    """What the project may still spend today; raises DailyLimitReached when nothing is left."""
    from core.settings import get_setting
    from memory import spend_log
    day_limit, spent = effective_limit("day"), spend_log.spend_today(workspace_id)
    if spent >= day_limit:
        raise DailyLimitReached(f"This project has used its daily spend limit (${day_limit:.2f}; ${spent:.2f} spent today). "
                                "Try again tomorrow, or ask an administrator to raise the limit in Settings.")
    return day_limit - spent


def run_scan(requested: float | None, project, fn, *args, **kwargs):
    """Run a scan under its ceiling and the project's daily ceiling: refuse it when today's spend is used up, cap it at
    what is left of the day, and add what it spent to the day's total."""
    import memory.db as db
    from memory import spend_log
    workspace_id = db.upsert_workspace(project) if project is not None else None
    if workspace_id is not None:
        left = day_allowance(workspace_id)
        requested = min(requested, left) if requested else left
    with ceiling("scan", requested) as tracker:
        before = tracker.spent_usd
        try:
            return fn(*args, **kwargs)
        finally:
            if workspace_id is not None:
                spend_log.add_spend(workspace_id, tracker.spent_usd - before)


def guarded(kind: str):
    """Decorator: run the function under the *kind* ceiling unless a limit is already active."""
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            with ceiling(kind):
                return fn(*args, **kwargs)
        return inner
    return wrap
