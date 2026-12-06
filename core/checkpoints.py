"""
core/checkpoints.py — B-071 (ADR-043): finished units of a scan's work, kept so a failed or cancelled scan can resume.

A unit is one call group: a stage's single result, one batch (surveyor, saboteur, controls), one chunk (root cause, actuary,
validator) or one finding (SRE). `resumable(stage, key, compute, type)` returns the stored output of this job's unit when there
is one and otherwise computes and stores it. The stage must be in `partial_result.STAGES`, so a new stage is checkpointed by
wrapping its call. Checkpoints are only used inside a scan job, with source retention on, and never touch the registry.
"""

from __future__ import annotations

import hashlib
import json
import threading
from functools import lru_cache
from pathlib import Path

from pydantic import TypeAdapter

from core import job_context
from core.partial_result import STAGES
from memory import scan_jobs as store

_active: set[int] = set()
_lock = threading.Lock()
INPUTS = "_inputs"


@lru_cache(maxsize=1)
def prompt_version() -> str:
    """A digest of the agents' source: a changed prompt changes it, so old outputs are never mixed with new prompts."""
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).resolve().parent.parent.joinpath("agents").glob("*.py")):
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def _digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:16]


def begin(inputs: dict) -> str | None:
    """Start using checkpoints for the current job. *inputs* names everything the outputs depend on. Stored outputs are kept
    only when every input is the same as when they were made; otherwise they are deleted and the scan starts from the
    beginning. Returns what changed ('' when nothing did), or None when checkpoints are not in use."""
    from core.retention import retention_days
    job_id = job_context.current_job()
    if job_id is None or retention_days() <= 0:
        return None
    now = {name: _digest(value) for name, value in inputs.items()} | {"agents": prompt_version()}
    raw = store.get_checkpoint(job_id, INPUTS, "")
    changed = [name for name, d in json.loads(raw).items() if now.get(name) != d] if raw else []
    if raw and changed:
        store.delete_checkpoints(job_id)
        store.set_resume(job_id, "start: inputs changed (" + ", ".join(changed) + ")")
    if not raw or changed:
        store.put_checkpoint(job_id, INPUTS, "", json.dumps(now))
    with _lock:
        _active.add(job_id)
    return ", ".join(changed)


def end(job_id: int) -> None:
    with _lock:
        _active.discard(job_id)


def resumable(stage: str, key: str, compute, type_):
    assert stage in STAGES, stage
    job_id = job_context.current_job()
    if job_id is None or job_id not in _active:
        return compute()
    adapter = TypeAdapter(type_)
    raw = store.get_checkpoint(job_id, stage, key)
    if raw is not None:
        try:
            output = adapter.validate_json(raw)
            from core import trace
            trace.checkpoint_hit()                               # B-098: this unit's time and tokens belong to an earlier attempt
            return output
        except ValueError:                       # stored by a release whose models differed: compute it again
            pass
    output = compute()
    store.put_checkpoint(job_id, stage, key, adapter.dump_json(output).decode())
    return output
