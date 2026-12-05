# B-070 report
Tests: `tests/test_b070_retry_policy.py` (12) ; full suite 1057 passed locally. Self-review only. Unverified: real provider errors (only injected faults); defaults engineer-confirmed 2026-12-05: 300 s timeout per request, 4 attempts, 2 s base backoff (doubling, jitter); revisit with real timings from the B-059 proof run.
Release: no migration; env settings above optional. Rollback: revert. Monitor: telemetry rows with agent ending ':retry'.
Replay misses are kept per stage in a ContextVar (anchor review of PR 64), cleared when the stage ends on both paths.
Note: failed attempts add to `llm_calls` in the result, so call counts rise on flaky days.
