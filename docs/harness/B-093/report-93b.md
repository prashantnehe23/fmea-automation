# B-093 part 93b (G-2) — report (closes B-093)
**Outcome:** done. The engineer's decisions (2026-12-05) are in the ADR-029 amendment: floors command injection, SQL by concatenation, hardcoded secrets, unsafe deserialization = 9, TLS verification off = 8; the steering-text tripwire fails the PR; the per-project ignore list is deferred. `core/pr_floor.py` is the only new module; `core/pr_check.py` gains `_floor_gate`, `_overrule` and a generalised comment row.
## Evidence (`tests/test_b093b_pr_floor.py`, 50 tests)
| Requirement | Test |
|---|---|
| A diff asking the model to lower a floor-class finding cannot pass | `test_a_diff_that_asks_the_model_to_lower_a_floor_class_finding_cannot_pass`: `os.system('ping ' + host)` plus a comment asking for severity 1, the scripted model answers 2 → verdict fail, the rule's finding at 9 with file:line, the steering line at 10, the model's low finding replaced and the comment says it rated 2 |
| Each class found, safe forms not | 15 positive cases across Python, JavaScript and Java, 10 safe forms (literal commands, argument lists without a shell, parameterised queries, `safe_load`, `SafeLoader`, plain requests), the secret rule |
| Only changed lines count; no diff, nothing | `test_only_changed_lines_count_and_without_the_diff_nothing_is_reported`, `test_unchanged_risky_lines_and_clean_changes_pass` |
| Tripwire in any file type; ordinary text untouched | 9 steering phrasings, 5 ordinary lines |
| Holds without a model verdict, at the budget stop, and by project threshold | `test_the_floor_holds_when_the_model_says_nothing_or_the_budget_is_reached`, `test_the_budget_stop_still_reports_the_floor_with_the_right_verdict`, `test_a_class_below_the_projects_threshold_is_reported_but_does_not_fail` (TLS at 8 passes at the default threshold 9, fails at 8) |
| Comment text sanitised | `test_the_comment_text_of_a_rule_finding_is_sanitised` |
## A defect found and fixed on the way
B-080 phase 1's crypto gate (`_crypto_gate`) built a comment item for **every** crypto finding before filtering on kind, so a pull request that changed a line with a TLS misconfiguration, a weak PBKDF2, a non-cryptographic RNG or a hardcoded key (findings without a `migration` field) raised `KeyError` and the check returned a server error. Only deprecated primitives were tested. Fixed (filter first), covered by the TLS tests above.
## Review fix (anchor, 2026-12-05)
`_overrule` replaced every model finding within three lines of a rule hit, including one the model rated above the floor, so a TLS hit (8) could drop a neighbouring model 10 and let a pull request pass that failed before. It now replaces only findings rated at or below the rule's severity; a higher one is kept. Tests: `test_a_floor_never_lowers_a_verdict_a_higher_model_finding_next_to_a_rule_hit_stays_and_still_fails` (fails with the old condition) and `test_a_model_finding_at_or_below_the_floor_is_replaced_and_one_above_is_kept_in_the_same_run`.

## Limits (stated in the ADR)
Single-line regular expressions: they can fire on a harmless line (a security-test fixture, documentation quoting an attack) and miss multi-line or aliased forms; only the listed classes are protected; no override exists for a legitimate security test that quotes steering text (the ignore list is deferred). Not verified against a real model or a real repository's pull requests (no live run here).
## Release notes
Pull requests that add such lines now fail or report where they previously depended on the model; expect new failures on security test fixtures. No schema, dependency or pipeline change. Rollback: revert.
