"""
core/job_context.py — B-060 (ADR-042): which scan job the current work belongs to, and whether it was cancelled.

A cancelled job raises ScanCancelled before its next model call (core/llm.py::_create), so no further call starts;
the one in flight finishes. A BaseException on purpose, like BudgetReached: agents catch Exception and carry on.
"""

from __future__ import annotations

import contextvars

_job: contextvars.ContextVar[int | None] = contextvars.ContextVar("fmea_scan_job", default=None)
_cancelled: set[int] = set()


class ScanCancelled(BaseException):
    """The scan was cancelled by a person; nothing more is spent and nothing is saved."""


class ScanCommitError(RuntimeError):
    """A write at the end of a scan failed: the scan was rolled back and nothing was saved (names the write)."""

    def __init__(self, step: str, cause: BaseException) -> None:
        super().__init__(f"Saving the scan failed at '{step}' ({type(cause).__name__}); nothing was saved.")
        self.step = step


def current_job() -> int | None:
    return _job.get()


def cancel(job_id: int) -> None:
    _cancelled.add(job_id)


def forget(job_id: int) -> None:
    _cancelled.discard(job_id)


def check_cancelled() -> None:
    job_id = _job.get()
    if job_id is not None and job_id in _cancelled:
        raise ScanCancelled("The scan was cancelled.")


def bind(job_id: int):
    return _job.set(job_id)


def unbind(token) -> None:
    _job.reset(token)
