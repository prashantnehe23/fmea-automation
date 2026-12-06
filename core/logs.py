"""
core/logs.py — B-067: structured logs with the run id, and the one record a failed scan leaves.

`FMEA_LOG_JSON=1` writes every log line as one JSON object (time, level, logger, message and, where given, the fields below).
A failed scan job is logged once, by `scan_failed`, with ids and names only: job, run, project, stage, error code, exception
class and the place in our own code where it was raised. Never the exception's text (it can quote scanned code, a prompt or a
key), the code, or a credential.
"""

from __future__ import annotations

import json
import logging
import os
import traceback
from datetime import datetime, timezone

FIELDS = ("event", "job_id", "run_id", "project", "stage", "code", "exc_type", "where", "kind")
log = logging.getLogger("fmea.scan")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out = {"ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(), "level": record.levelname,
               "logger": record.name, "msg": record.getMessage()}
        out.update({k: getattr(record, k) for k in FIELDS if hasattr(record, k)})
        return json.dumps(out, default=str)


def configure() -> None:
    """Called at start-up: JSON lines when FMEA_LOG_JSON is set."""
    if os.environ.get("FMEA_LOG_JSON", "").lower() in ("1", "true", "yes"):
        root = logging.getLogger()
        if not root.handlers:
            root.addHandler(logging.StreamHandler())
        for handler in root.handlers:
            handler.setFormatter(JsonFormatter())
        root.setLevel(min(root.level or logging.INFO, logging.INFO))


def _where(exc: BaseException) -> str:
    frames = traceback.extract_tb(exc.__traceback__)
    return f"{os.path.basename(frames[-1].filename)}:{frames[-1].lineno} {frames[-1].name}" if frames else ""


def scan_failed(job_id: int, run_id: str | None, project: str, stage: str, code: str, exc: BaseException, kind: str) -> None:
    log.error("scan failed", extra={"event": "scan_failed", "job_id": job_id, "run_id": run_id, "project": project, "stage": stage,
                                    "code": code, "exc_type": type(exc).__name__, "where": _where(exc), "kind": kind})
