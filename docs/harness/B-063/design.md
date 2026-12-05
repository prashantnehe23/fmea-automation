# B-063 design
Ceilings: `budget.ceiling(kind)` / `guarded(kind)` / `run_scan` in core/budget.py; defaults in settings. An outer limit (PR check) is never replaced.
Entry points capped: run_fmea (scan, GitHub scan), apply_and_rescan, fix_proposal.propose, enrich_business_context, chat (TurnContext.tracker, activated by _Pump.next and chat_turn; prepare_turn guarded). PR check: own limit, `keep_partial=False`. Imports/SARIF make no model call (no call site found).
Retry storm: failed tries add calls, not dollars, so a pure error storm is bounded by attempts; a retry never starts once the ceiling is reached (check per attempt).
Replay reports the recorded tokens through the normal counters, so it stops at the same call (test).
Partial result (option A): `run_fmea` wraps `_run_fmea`; on BudgetReached the pipeline records a `ScanProgress` (core/partial_result.py) at each stage boundary (`enter`/`record`; one ordered `STAGES` list); on BudgetReached `partial_result.build(progress)` flags unscored findings and lists stages not run.
Daily ceiling: `memory/spend_log.py` (own table, idempotent), checked and updated in `budget.run_scan` and, for the PR check (verdict `neutral` when refused), in `core/pr_check.py`.
