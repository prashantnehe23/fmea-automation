# B-080 phase 2a — report
**Outcome:** 2a done (stage, context pass, manifest versions, OSV enricher, vocabulary 0.3.0). 2b and 2c open.
## Evidence
Full suite: see the PR (`tests/test_b080_phase2a.py` adds 23 tests).
| Requirement | Test |
|---|---|
| Stage after `root_cause`, inside the stage machinery; spend stop keeps the deterministic inventory | `test_the_crypto_stage_comes_right_after_root_cause`, `test_a_spend_stop_at_the_crypto_stage_keeps_the_deterministic_inventory`, the B-063 stage-stop tests (which iterate over `STAGES`) |
| Model answers only as ontology-valid triples about assets the scan found; never creates assets | `test_invented_assets_unknown_predicates_bad_values_and_duplicates_are_dropped_and_counted`, `test_valid_triples_are_kept_and_the_prompt_asks_only_about_flagged_assets`, `test_an_unusable_answer_degrades_to_no_context` |
| At most 40 assets; no call when nothing is flagged; code only in a B-091 block | `test_at_most_forty_assets_are_asked_about`, `test_no_flagged_assets_means_no_model_call`, `test_code_reaches_the_prompt_only_inside_a_code_block` |
| Spend stop is not swallowed; a provider error degrades | `test_a_model_error_degrades_and_a_spend_stop_still_stops` |
| OSV best effort: closed network degrades, one attempt, 5 s, switch, one default constant | `test_with_the_network_closed_the_lookup_degrades_and_the_scan_goes_on`, `test_the_switch_and_the_single_default_constant`, `test_an_odd_answer_degrades_or_is_ignored` |
| Only a name and a version leave | `test_advisories_are_matched_to_the_assets_that_were_asked_about` (asserts the query keys) |
| Manifest versions | `test_manifests_give_exact_versions_and_ranges_are_not_versions` |
| Pipeline integration | `test_a_pipeline_run_carries_context_and_enrichment_and_keeps_the_assets_the_scan_found` |
## Not verified
OSV was never called live (the sandbox has no route to it): the request and response shapes follow OSV's documented `querybatch` API and are tested against a fake; Go versions are sent without the leading `v`, which should be confirmed on first live use. The model context pass was not run against a real model (replay recordings do not exist yet; B-059). Self-review only.
## Release notes
New outbound host `api.osv.dev` (on by default, engineer's decision 2026-12-05; `FMEA_OSV_LOOKUP=0` off). New result keys `crypto_inventory.context` and `.enrichment`. Vocabulary 0.3.0. The `crypto` stage costs one model call when assets are flagged; it is inside the spend ceiling. Rollback: revert.
