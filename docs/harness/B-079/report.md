# B-079 report
## Phase (a): vocabulary 0.6.0 (ADR-037 decisions 1 and 2 amendments in the ADR)
| Criterion | Evidence |
|---|---|
| Every edge/chain is a validated triple with confidence and evidence (schema level) | `test_validator_accepts_a_chain_with_edges_scores_subsumed_nodes_and_cut_points`, `test_validator_rejects_a_chain_edge_without_evidence_or_confidence`, `test_validator_rejects_an_edge_that_is_only_referenced`, `test_validator_rejects_malformed_chain_triples` |
| Chain Turtle is byte-stable (schema level; end to end in phase d) | `test_chain_turtle_is_byte_stable_regardless_of_input_order` |
| Vocabulary final and lock updated | `test_adr037_vocabulary_is_final_with_the_hyphenated_trust_boundary_term`, `test_vocab_matches_the_latest_version_lock_entry` |

Full suite: 1356 passed. Negative control: the new tests failed (7) before the vocabulary change.
Unverified (later phases): linker, rejection/retry of schema-violating model output, fixtures, scoring, remediator ranking, evaluation. Cost: no model calls in this phase.
Rollback: revert the commit.

## Phase (b): Go in the code index
| Criterion | Evidence |
|---|---|
| Go in the index, grammar exact-pinned | `requirements.txt` `tree-sitter-go==0.25.0`; `test_symbols_carry_the_receiver_type_and_the_line` |
| Calls resolve through fields, packages external | `test_calls_resolve_through_struct_fields_and_receivers` |
| net/http, gin, echo entry points (+ group prefixes, main) | `test_net_http_entry_points_and_main`, `test_gin_groups_are_joined_into_the_route`, `test_echo_groups_are_joined_into_the_route` |
| Sinks (gin `c.Query` and `URL.Query()` are not SQL sinks) | `test_sinks` |
| Broken Go does not raise | `test_broken_go_does_not_raise_and_other_languages_are_unaffected` |
Full suite 1413 passed (8 new; all 8 failed before). pip-audit on requirements.txt: no known vulnerabilities; abi3 wheels exist for manylinux and macOS arm64. Container image: **not built locally (no Docker daemon in this session); the CI "Container image builds and passes the smoke test" check covers it.** Known limits: see ADR-025 addendum.

## Rider (tagged B-080): tests never reach the network
`tests/conftest.py` autouse fixture `_no_outbound_urlopen` refuses `urllib.request.urlopen` to any host but loopback unless a test patches it. Check: with the guard raising a non-catchable `BaseException`, the full suite (1413) passes except its own three guard tests, so no test makes an outbound call (two did: the OSV network-closed test now simulates the closed network at `urlopen`, and the register-severity scan test turns the lookup off since scoring is its subject). Tests: `tests/test_b080_no_network.py`.

## Phase (c1): the pure linker module
| Criterion | Evidence |
|---|---|
| Edges/chains are validated triples with confidence and file:line evidence | `test_every_edge_and_chain_is_a_validated_triple_with_confidence_and_evidence`, `test_edges_carry_file_line_evidence_that_exists_and_a_confidence` |
| Schema-violating answer rejected, retried, never stored | `test_a_schema_violating_answer_is_retried_once_then_dropped_and_never_stored` (6 shapes), `test_a_valid_second_answer_is_used` |
| Each synthetic fixture composes its chain; planted impossible edge rejected; retagged-action reproduced | `test_each_fixture_composes_its_labelled_chain_with_scores` (3), `test_the_planted_impossible_edge_is_rejected_and_counted` (3), `test_the_retagged_action_chain_is_reproduced_end_to_end`, `test_a_cycle_closing_edge_is_rejected` |
| Caps (degree 25, path 4), scoring, cut point | `test_node_degree_is_capped_at_25`, `test_a_chain_is_never_longer_than_four_findings_and_the_cut_is_counted`, `test_chain_occurrence_is_the_product_rounded_and_never_below_one`, `test_the_cut_point_is_the_finding_on_most_chains` |
| Determinism; findings framed as data | `test_the_triples_are_sorted_and_identical_across_runs`, `test_the_prompt_frames_findings_as_data_and_asks_for_the_vocabulary_only`, `test_instructions_inside_a_finding_title_stay_inside_the_data_block` |
Negative controls (module broken on purpose, tests failed): evidence check removed 11 failed, cycle check removed 3, min instead of product 4, no retry 7. Cost in the fixtures: one model call per chunk (1 per fixture), 2 when the first answer is invalid. Occurrence by the product shrinks long chains (four findings with occurrence 8, 8, 7, 9 give 4). Unverified: the stage in the pipeline, spend ceiling and cancel (c2), Turtle export, diagram and remediator (d).

## Phase (c2): the linker stage in the pipeline
| Criterion | Evidence |
|---|---|
| Stored validated triples in the scan result; counters in `chains_stats` | `test_the_scan_result_carries_chains_and_their_counters`, `test_the_chain_uses_the_scored_severity_occurrence_and_detection`, `test_the_result_serialises_with_its_chains` |
| Stage order, progress announcement, `stages_not_run` | `test_the_stage_sits_between_the_judge_and_the_registry`, `test_a_spend_stop_when_the_stage_starts_is_a_partial_result_that_starts_at_the_linker`, `test_a_stop_after_the_stage_keeps_the_chains` |
| Spend ceiling and cancel inside the model call | `test_a_spend_stop_inside_the_model_call_is_the_same_partial_result`, `test_a_cancel_inside_the_model_call_cancels_the_scan` |
| Degrade on an ordinary failure; invalid answers | `test_an_ordinary_failure_of_the_call_degrades_and_the_scan_completes`, `test_an_invalid_answer_twice_is_a_partial_chains_result_not_a_failed_scan` |
| Checkpoint (B-071): a resumed scan does not repeat the call | `test_a_resumed_scan_does_not_repeat_the_linker_call` (key `chunk:<ids>:<prompt version>`) |
| Estimate | `test_the_estimate_counts_one_linker_call_per_sixty_findings` |
| Front end names the stage | vitest `PartialScan.test.jsx` ("Exploit chains") |
Negative controls: no checkpoint wrapper, 1 failed; a degrade handler that catches nothing, 1 failed. A defect found while writing this: my helper was first inserted between `@budget.guarded("scan")` and `run_fmea`, which removed the ceiling from scans; `test_every_model_calling_entry_point_runs_under_a_ceiling` caught it. Full suite 1493 passed; vitest PartialScan 4 passed.
Behaviour notes: fewer than two scored findings make no model call (`status` "none"); an ordinary failure gives `status` "failed" with no detail in the result (it is logged); a spend stop before the stage ends the scan as a partial result without `chains`. Cost: one model call per chunk of at most 60 findings (the estimate counts it), plus one retry only when the first answer is invalid. No migration; stored tags of an earlier run are ignored for finding ids the scan does not have.
Unverified: a real-model run of the tagging prompt (needs a key and the B-046 baselines; the fixtures use a scripted model), Turtle export, diagram, remediator ranking (phase d).

## Phase (d): Turtle export, chain diagram, remediator ranking
| Criterion | Evidence |
|---|---|
| Turtle of chains byte-stable across identical rescans | `test_the_turtle_export_is_byte_stable_across_identical_rescans` (two scans, and after the snapshot's JSON round trip), `test_the_turtle_export_does_not_depend_on_triple_order_and_parses_to_the_same_graph` (parsed by rdflib) |
| Route in the policy tables, read-only, hidden from non-members | `test_the_chains_route_is_in_both_policy_tables`, `test_the_chains_route_serves_turtle_to_a_reader_and_hides_it_from_others`, plus the existing table-enumeration test |
| Fixes ordered by chain weight, then RPN; unchanged without chains | `test_fixes_are_applied_by_chain_weight_then_rpn`, `test_without_chains_the_order_is_by_rpn_as_before`, `test_chain_weight_is_the_sum_of_the_rpn_of_the_chains_through_a_finding` |
| Before/after chain weight on the in-memory rescan | `test_each_fix_reports_the_chain_weight_before_and_after_the_in_memory_rescan`, `test_a_rescan_that_still_has_the_chain_reports_its_new_weight` |
| Diagram with per-edge evidence and confidence, in the scan view | vitest `ChainDiagram.test.jsx` (5) |
A defect found on the way: `FailureMode(**stored)` drops `finding_id` (its input coercion keeps only known keys), so the remediation route would have matched no chain; the route restores the id (`test_the_remediation_route_gives_the_findings_their_ids_back_so_chain_weights_match`). The same loss may affect other readers of stored findings; not changed here.

**Chain RPN against finding RPN (the three synthetic fixtures, model scripted):**
| fixture | chain S·O·D | chain RPN | member RPNs | highest member | sum of members |
|---|---|---|---|---|---|
| ci_release (4 findings) | 9·4·7 | 252 | 384, 392, 315, 324 | 392 | 1415 |
| web_admin (3) | 9·2·6 | 108 | 240, 270, 168 | 270 | 678 |
| data_export (2) | 8·4·6 | 192 | 210, 288 | 288 | 498 |
In all three the chain RPN is below every member's RPN, because Occurrence is the product of the members' occurrence/10 (4 findings with O 8, 8, 7, 9 give 4). A chain can exceed its members only when their weak points complement each other (one member with S 9 and D 2, another with S 2 and D 9, both O 8, give a chain 9·6·9 = 486 against 144 each). So under the accepted formula the chain RPN does not show "a chain is worse than its parts"; the ranking therefore uses the sum of chain RPN through a finding, which is about membership, not magnitude. For the engineer: whether chain Occurrence should shrink with length at all.
Full suite: see the PR. Unverified: a real-model run; the ADR-032 eval suite criterion (no such runner exists for these fixtures; the fixtures run in the normal test suite; the public advisory repositories are evaluated with the B-046 baselines, as decided).

## Amendment 2026-12-06: chain Occurrence is the minimum (engineer decision), and the stored-finding id fix (B-061)
ADR-037 decision 4 is amended with the dated decision and the reason. `core/chain_linker.chain_scores` now returns (max S, min O, max D). Tests updated: `tests/chain_fixtures.py` expected scores, `test_chain_occurrence_is_the_minimum_of_the_members`, `test_chain_scores_take_the_extreme_of_each_dimension_over_the_members`, `test_the_chain_uses_the_scored_severity_occurrence_and_detection`. The earlier tables and the formula in this report and in design.md are superseded by this section.
**Chain RPN against finding RPN, new formula (same fixtures):**
| fixture | chain S·O·D | chain RPN | member RPNs | highest member | was (product) |
|---|---|---|---|---|---|
| ci_release (4) | 9·7·7 | 441 | 384, 392, 315, 324 | 392 | 252 |
| web_admin (3) | 9·5·6 | 270 | 240, 270, 168 | 270 | 108 |
| data_export (2) | 8·6·6 | 288 | 210, 288 | 288 | 192 |
Only ci_release exceeds its highest member; the other two equal it (that member already has the chain's maximum S and D and the lowest O). The chain RPN is now never below the highest member's unless S or D come from different members with a lower O elsewhere.
B-061 follow-up: `core.findings.failure_from_stored` restores the stored `finding_id` (valid ids only) and replaces `FailureMode(**stored)` in `memory/analysis_cache.py`, `memory/workspace_store.py`, `api/routers/remediation.py` (two sites) and `workflows/fmea_pipeline.py` (imported findings). Tests: `tests/test_b061_finding_id_round_trip.py` (9; with the helper reverted at the cache and route sites 3 fail). I did not put the id into `FailureMode`'s coercion: the saboteur builds findings from model output with `FailureMode(**item)`, so a model-written `finding_id` would be kept by the registry matcher ("a carried id is kept"); the constructor still ignores it (tested).
Fix ordering (sum or max of chain RPN) is unchanged, pending the engineer.

## Amendment 2026-12-06 (e): fix order is greedy marginal (engineer decision, ADR-037 decision 5 amended)
`core/chain_linker.fix_order` / `fix_reason`; `agents/remediator.apply_and_rescan` applies fixes in that order; `RemediationResult` gains `fix_order` and `fix_reason`; the remediation page lists results in fix order with the reason. The phase-d rule (chain weight first) is replaced; its test now states the new behaviour (`test_a_finding_that_breaks_a_chain_goes_before_a_standalone_finding_it_outvalues`).
| Criterion | Evidence |
|---|---|
| A hub on overlapping chains is counted once after it is fixed | `test_a_hub_on_overlapping_chains_is_counted_once_after_it_is_fixed` (hub removes 2 chains worth 580; the next finding on the shared chain removes only the chain still standing) |
| A standalone high RPN is not starved by a weak chain | `test_a_standalone_high_rpn_finding_is_not_starved_by_a_weak_chain` |
| Deterministic; no chains = old order | `test_the_order_is_deterministic_for_ties_and_for_any_chain_order`, `test_without_chains_the_order_is_the_old_rpn_order_with_input_order_for_ties` (3 shapes), `test_without_chains_the_remediator_order_is_the_old_one` |
| Each fix says what it removes | `test_each_fix_says_what_it_removes`, `test_the_remediator_applies_fixes_in_greedy_order_and_reports_what_each_removes`, vitest `RemediationOrder.test.jsx` |
| Numbers | below; `test_greedy_never_removes_less_than_the_other_rules_after_the_first_pick_and_wins_on_overlap`, `test_greedy_matches_the_best_order_for_one_pick_by_brute_force` |
Negative control: counting a chain again after it is broken fails 2 tests.
Tie-break: own RPN, then input order (not finding_id) so that with no chains the order equals the old stable RPN order exactly.

**Risk removed after the first k fixes** (own RPN of the fixed findings plus the RPN of the chains they break; chain RPN with the minimum rule):
| scenario (standing total) | k | own RPN only (before B-079) | (a) chain weight first | (c) own + chain weight, once | (d) greedy |
|---|---|---|---|---|---|
| ci_release (1931) | 1 / 3 / 5 | 833 / 1541 / 1931 | 833 / 1541 / 1931 | 833 / 1541 / 1931 | 833 / 1541 / 1931 |
| web_admin (1073) | 1 / 3 / 5 | 540 / 948 / 1073 | same | same | 540 / 948 / 1073 |
| data_export (886) | 1 / 3 / 5 | 576 / 886 / 886 | same | same | 576 / 886 / 886 |
| hub, added (1830) | 1 | 500 | 700 | 700 | 700 |
| hub, added | 2 | 700 | 1000 | 1000 | **1200** |
| hub, added | 3 | 1500 | 1100 | 1500 | 1500 |
| hub, added | 5 | 1690 | 1270 | 1690 | 1690 |
The three fixtures have one chain each, so every rule gives the same numbers there; they cannot tell the rules apart. The added "hub" scenario (seven findings, three overlapping chains of RPN 300, 280, 100, one standalone finding with RPN 500; in `tests/test_b079e_fix_order.py`) can. Findings: (a) is worse than the old own-RPN order after 3 and 5 fixes (1100 against 1500, 1270 against 1690) because it leaves the standalone 500 until last; (c) matches greedy after 1, 3 and 5 but is behind after 2 (1000 against 1200) because it counts the already-broken chain of the next hub member again; greedy is best at every k shown (and equals the brute-force best for one pick on every scenario). The hub scenario is invented to exercise overlap; no real scan has been measured.
