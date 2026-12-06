"""B-074: run the batch calls of a scan stage together, under a concurrency limit, and give the results back in batch order.

Each worker runs in its own copy of the caller's context, so the scan's usage counters, spend tracker, job id (cancel),
stage and replay-miss list work across threads. A BaseException raised in a worker (spend limit, cancel, provider block)
reaches the caller: batches not yet started are dropped, those in flight finish."""
from __future__ import annotations

import contextvars
import os
from concurrent.futures import ThreadPoolExecutor

DEFAULT_LIMIT = 3


def limit() -> int:
    """Calls in flight at once within one stage (FMEA_BATCH_CONCURRENCY, default 3; 1 runs batches one after the other)."""
    try:
        return max(1, int(os.environ.get("FMEA_BATCH_CONCURRENCY", DEFAULT_LIMIT)))
    except ValueError:
        return DEFAULT_LIMIT


def ordered_map(function, items: list) -> list:
    """[function(item) for item in items], with up to limit() calls at once; results in the order of items."""
    n = min(limit(), len(items))
    if n <= 1:
        return [function(item) for item in items]
    from core import llm
    llm._current_usage()                       # make sure the scan's counter exists before the context is copied
    with ThreadPoolExecutor(max_workers=n) as pool:
        futures = [pool.submit(contextvars.copy_context().run, function, item) for item in items]
        try:
            return [f.result() for f in futures]
        except BaseException:
            for f in futures:
                f.cancel()                      # batches not yet started are not worth paying for
            raise
