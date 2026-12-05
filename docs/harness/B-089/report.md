# B-089 report

Covered by [ADR-041](../../decisions/ADR-041-stable-finding-id.md); no new ADR. Branch `claude/b061-stable-finding-id` (reused, fast-forwarded to `origin/main` first).

## Change
- `workflows/fmea_pipeline.py`: before scoring, each finding takes its registry row's `finding_id` (and canonical name) via `match_finding_ids`; `locked_rpn` is keyed by id; the validator skip, the claimed set, the dedup step and the new-scenario list use ids. Ids on failures are kept by the later stamping step (only child records are blanked and re-stamped).
- `agents/actuary.py`: locked lookup by `f.finding_id`.
- `core/pr_check.py`: baseline states, risks, new and regressed findings pair by id.
- Tests that fake the actuary or call it keyed locked scores by name; they now key by id (`test_finding_lifecycle.py`, `test_pr_check.py`, `test_scenario_registry.py`).

## Evidence
- `python -m pytest tests -q`: 1033 passed before the new file, then 1037 with `tests/test_b089_id_keying.py` (4 tests); the 4 new tests fail on the old code (checked by stashing the three source files) and pass on the new.
- AC1 `test_ac1_...`: two same-name findings, one fixed and one open, then the reverse: the PR check names only the fixed one as regressed.
- AC2 `test_ac2_..._through_a_rescan` (real actuary, reordered rescan, different locked scores per id) and `test_ac2_the_actuary_pairs_...` (direct).
- AC3 `test_ac3_...` is grep-based: it fails if `by_name`, `states.get(n)` or name-keyed dict comprehensions return to `core/pr_check.py`, or name-keyed locked lookups to the actuary or pipeline. `core/pr_check.py::_known_elsewhere` still compares names by word overlap as a rename heuristic against the stored snapshot; it pairs nothing.
- CI result is in the PR.

## Not verified
A live-model scan or PR check; the independent subagent review (self-review only).
