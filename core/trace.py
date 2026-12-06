"""
core/trace.py — B-098 (ADR-045), with B-072's in-run checks: the decision trace of a scan.

One span per stage (written when `telemetry.agent_span` closes) and small events for decisions (an item created, dropped,
scored, adjusted or rejected, and the warnings). Only ids, counts, numbers and two closed lists (event kinds and reasons)
can be stored: `_clean` refuses anything else, so no source, prompt, model text, evidence quote or key can reach the table.
A trace write that fails is logged and never fails a scan. Warnings never fail a scan either.

Spans and events are written from the scan's own thread (the thread that set the scan context in core/telemetry.py);
model calls made by worker threads are counted in the stage's token and repair totals, not as events.
"""

from __future__ import annotations

import contextvars
import json
import logging
import re
import threading
from contextlib import contextmanager
from datetime import datetime
from datetime import datetime

from memory import trace_store as store

_log = logging.getLogger(__name__)

EVENT_KINDS = frozenset({"item_created", "item_dropped", "score_set", "score_adjusted", "rejected", "warning"})
REASONS = frozenset({
    "duplicate_of_other_batch", "over_cap", "merged_by_place", "failed_schema", "unevidenced_edge",       # why an item was dropped or rejected
    "repaired_output", "truncated_reply", "citation_outside_file",                                          # B-072 warnings
    "slower_than_baseline", "more_tokens_than_baseline", "count_far_from_history",
})
NUMBER_KEYS = frozenset({"severity", "occurrence", "detection", "rpn", "from_severity", "from_occurrence", "from_detection", "from_rpn",
                         "delta_rpn", "locked", "imported", "line", "lines", "baseline", "factor"})
_FINDING_ID = re.compile(r"^f_[0-9a-f]{16}$")                                    # ADR-041: the only way a finding is named here
_LOCATION = re.compile(r"([\w./\\-]+\.\w{1,8}):(\d+)")


class TraceRejected(ValueError):
    """Something that is not an id, a count, a number or a listed kind or reason was offered to the trace."""


def _clean(kind, finding_id, reason, n, numbers: dict) -> dict:
    if kind not in EVENT_KINDS:
        raise TraceRejected(f"unknown event kind {kind!r}")
    if reason is not None and reason not in REASONS:
        raise TraceRejected(f"unknown reason {reason!r}")
    if finding_id is not None and not (isinstance(finding_id, str) and _FINDING_ID.match(finding_id)):
        raise TraceRejected("a finding is named by its id only")
    if n is not None and (isinstance(n, bool) or not isinstance(n, int)):
        raise TraceRejected("n is a count")
    for key, value in numbers.items():
        if key not in NUMBER_KEYS or isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TraceRejected(f"{key!r} is not an allowed number")
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in numbers.items()}


# ── the scan's trace state (thread-local, like core/telemetry's context) ──────────────────────────────────────────

_local = threading.local()
_sink: contextvars.ContextVar = contextvars.ContextVar("fmea_trace_warning_sink", default=None)


class _State:
    def __init__(self, run_id: str, workspace_id: int | None, model: str, job_id: int | None, attempt: int) -> None:
        self.run_id, self.workspace_id, self.model, self.job_id, self.attempt = run_id, workspace_id, model, job_id, attempt
        self.pending: dict[str, dict] = {}
        self.buffer: list[tuple] = []                       # events wait here and are written in one transaction when a stage closes


def begin(run_id: str, workspace_id: int | None, model: str) -> None:
    """Start tracing a scan (called by telemetry.set_scan_context)."""
    try:
        from core import job_context
        job_id = job_context.current_job()
        attempt = 1
        if job_id is not None:
            from memory import scan_jobs
            attempt = int((scan_jobs.get(job_id, with_result=False) or {}).get("attempt") or 1)
        _local.state = _State(run_id, workspace_id, model, job_id, attempt)
    except Exception:
        _log.warning("trace could not start", exc_info=True)
        _local.state = None


def _flush(state: _State) -> None:
    rows, state.buffer = state.buffer, []
    try:
        store.add_events(rows)
    except Exception:
        _log.warning("trace events dropped (%d)", len(rows), exc_info=True)


def end() -> None:
    state = _state()
    if state is not None:
        _flush(state)
    _local.state = None


def _state() -> _State | None:
    return getattr(_local, "state", None)


@contextmanager
def warning_sink(sink):
    """*sink(stage, reason, n)* is called for every warning, so the job can announce it (B-072: on the progress stream)."""
    token = _sink.set(sink)
    try:
        yield
    finally:
        _sink.reset(token)


def _stage(stage: str | None) -> str:
    if stage:
        return stage
    from core.telemetry import current_stage
    return current_stage() or ""


def event(kind: str, *, stage: str | None = None, finding_id: str | None = None, reason: str | None = None, n: int | None = None,
          **numbers) -> None:
    state = _state()
    if state is None:
        return
    stage = _stage(stage)
    try:
        detail = _clean(kind, finding_id, reason, n, numbers)
        state.buffer.append((state.run_id, state.job_id, state.workspace_id, stage, finding_id, kind, reason, n,
                             json.dumps(detail) if detail else None, datetime.now().isoformat()))
    except Exception:
        _log.warning("trace event dropped (%s)", kind, exc_info=True)
        return
    if kind == "warning":
        sink = _sink.get()
        if sink is not None:
            try:
                sink(stage, reason, n)
            except Exception:
                _log.warning("trace warning sink failed", exc_info=True)


def counts(items_in: int | None = None, items_out: int | None = None) -> None:
    """Items the current stage took in and put out (a number of findings, batches, chunks)."""
    state = _state()
    if state is not None:
        pending = state.pending.setdefault(_stage(None), {})
        if items_in is not None:
            pending["items_in"] = int(items_in)
        if items_out is not None:
            pending["items_out"] = int(items_out)


_hits: contextvars.ContextVar = contextvars.ContextVar("fmea_trace_checkpoint_hits", default=None)


def begin_stage() -> list:
    """Called when a stage opens: a list the units of that stage (in any worker thread) append to when they come from a checkpoint."""
    hits: list = []
    _hits.set(hits)
    return hits


def checkpoint_hit() -> None:
    """A unit of the current stage came from a stored checkpoint (ADR-043), so its time and tokens are not this attempt's."""
    hits = _hits.get()
    if hits is not None:
        hits.append(1)


def _factor() -> float:
    from core.settings import get_setting
    try:
        return max(1.0, float(get_setting("trace_baseline_factor")))
    except (TypeError, ValueError):
        return 3.0


def end_span(stage: str, started_at: str, duration_ms: float, prompt_tokens: int, completion_tokens: int, cost_usd: float,
             status: str, repairs: int, truncated: int, from_checkpoint: bool = False) -> None:
    """Write the stage's span and derive the warnings from it (called by telemetry.agent_span when the stage closes)."""
    state = _state()
    if state is None:
        return
    pending = state.pending.pop(stage, {})
    try:
        from core.checkpoints import prompt_version
        from core.providers import provider_for_model
        span = dict(run_id=state.run_id, job_id=state.job_id, workspace_id=state.workspace_id, attempt=state.attempt, stage=stage,
                    started_at=started_at, duration_ms=round(duration_ms, 1), status=status, model=state.model,
                    provider=provider_for_model(state.model), prompt_version=prompt_version(), prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens, cost_usd=cost_usd, items_in=pending.get("items_in"), items_out=pending.get("items_out"),
                    repairs=repairs, truncated=truncated, from_checkpoint=int(from_checkpoint))
        rows, state.buffer = state.buffer, []
        store.add_span_with_events(span, rows)               # the events of the work so far and the span, in one transaction
    except Exception:
        _log.warning("trace span dropped (%s)", stage, exc_info=True)
        return
    if status == "ok":
        _warn_about(state, stage, span)
    _flush(state)


def _warn_about(state: _State, stage: str, span: dict) -> None:
    """B-072: cheap checks as a stage finishes. Warnings only: a scan with warnings completes."""
    try:
        if span["repairs"]:
            event("warning", stage=stage, reason="repaired_output", n=span["repairs"])
        if span["truncated"]:
            event("warning", stage=stage, reason="truncated_reply", n=span["truncated"])
        if span["from_checkpoint"]:
            return                                              # earlier attempts' numbers: not this run's behaviour
        factor = _factor()
        base, history = store.history(stage, state.model, state.workspace_id, state.run_id)
        tokens = span["prompt_tokens"] + span["completion_tokens"]
        if base.get("duration_ms") and span["duration_ms"] > factor * base["duration_ms"]:
            event("warning", stage=stage, reason="slower_than_baseline", n=int(span["duration_ms"]), baseline=int(base["duration_ms"]), factor=factor)
        if base.get("tokens") and tokens > factor * base["tokens"]:
            event("warning", stage=stage, reason="more_tokens_than_baseline", n=tokens, baseline=int(base["tokens"]), factor=factor)
        out = span["items_out"]
        history = history if out is not None else []
        if len(history) >= 3:
            middle = sorted(history)[len(history) // 2]
            if middle >= 3 and (out > factor * middle or out < middle / factor):
                event("warning", stage=stage, reason="count_far_from_history", n=out, baseline=int(middle), factor=factor)
    except Exception:
        _log.warning("trace checks failed", exc_info=True)


def check_citations(failures, files: dict[str, str]) -> None:
    """B-072: a finding that cites a line beyond the end of the file it names (the file is one of the scanned ones)."""
    if _state() is None:
        return
    for f in failures:
        m = _LOCATION.search(f.evidence or "")
        if not m or not getattr(f, "finding_id", ""):
            continue
        path, line = m.group(1).replace("\\", "/"), int(m.group(2))
        key = next((p for p in files if p == path or p.endswith("/" + path) or path.endswith("/" + p)), None)
        if key is None:
            continue
        lines = files[key].count("\n") + 1
        if line < 1 or line > lines:
            event("warning", stage="saboteur", finding_id=f.finding_id, reason="citation_outside_file", line=line, lines=lines)
