# B-070 report
Tests: `tests/test_b070_retry_policy.py` (12) ; full suite 1057 passed locally. Self-review only. Unverified: real provider errors (only injected faults); the 600 s default timeout is a guess to tune with the engineer.
Release: no migration; env settings above optional. Rollback: revert. Monitor: telemetry rows with agent ending ':retry'.
Replay misses are kept per stage in a ContextVar (anchor review of PR 64), cleared when the stage ends on both paths.
Note: failed attempts add to `llm_calls` in the result, so call counts rise on flaky days.
