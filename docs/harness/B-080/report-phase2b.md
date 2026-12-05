# B-080 phase 2b — report
**Outcome:** 2b done: agility policy (API only), deterministic remediator stubs, CBOM per release. 2c (quantum-exposure rating, option 1) follows in its own PR.
## Evidence (`tests/test_b080_phase2b.py`, 27 tests)
| Requirement | Test |
|---|---|
| Policy validated, stored, shown, cleared per project | `test_a_bad_policy_is_refused_with_a_plain_message` (7 cases), `test_a_good_policy_is_cleaned_...`, `test_the_policy_is_set_shown_and_cleared_per_project_through_the_api` |
| Enforced on every scan | `test_an_algorithm_outside_the_allowed_list_is_a_policy_violation_with_its_place`, `test_new_quantum_vulnerable_use_violates_a_post_quantum_requirement_but_existing_use_and_pqc_do_not`, `test_a_scan_reads_the_projects_stored_policy` |
| Stubs: four kinds, language of the file, deterministic, no vectors, fail until filled in | `test_stubs_exist_for_each_quantum_vulnerable_use_...`, `test_no_stub_contains_a_test_vector_or_key_material`, `test_every_python_stub_fails_when_run_so_it_cannot_pass_as_evidence` (runs pytest on each), `test_the_other_languages_stubs_fail_by_construction`, `test_the_stubs_route_serves_the_latest_stored_inventory` |
| Release CBOM: named, immutable, schema-valid, OSV in `vulnerabilities`, context in notes | `test_a_release_freezes_the_latest_stored_inventory_as_a_valid_cyclonedx_document`, `test_a_release_never_changes_and_its_label_cannot_be_reused`, `test_a_bad_label_is_refused` (7), `test_only_security_roles_create_releases_and_every_role_may_read_them` |
## Design notes
Policy changes go through the existing project PATCH, but a body that includes `crypto_policy` needs `ci_config` (engineer's decision 2026-12-05): `test_only_security_roles_may_set_a_crypto_policy_and_other_project_fields_keep_their_permission` (risk manager and developer get 403, security engineer succeeds, other fields unchanged). Release creation needs `ci_config`. A release stores the CBOM text at creation; later scans never alter it. The table `cbom_releases` is created with `CREATE TABLE IF NOT EXISTS`; `projects.crypto_policy` is an idempotent ALTER.
## Not verified
Stubs for non-Python languages were checked for their failing construct, not compiled or run (no JDK, .NET or Node test project here). The policy has no UI (decision D4). A release records the project's latest stored scan at that moment; there is no way to freeze an older scan. Self-review only.
## Release notes
New table and column, three routes, one stubs route; policy findings appear in `crypto_inventory.findings`; `crypto_inventory.stubs` is new. Rollback: revert (the table and column stay, unused).
