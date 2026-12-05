# B-080 phase 2c — report (closes B-080)
**Outcome:** quantum exposure as a separate per-asset rating (engineer, 2026-12-05: option 1; register severity unchanged; revisit after pilots). With 2a and 2b, every B-080 criterion is met. Reports: `report.md` (phase 1), `report-phase2a.md`, `report-phase2b.md`, this file.
## Evidence (`tests/test_b080_phase2c.py`, 16 tests)
| Requirement | Test |
|---|---|
| Only quantum-vulnerable code assets are rated | `test_only_quantum_vulnerable_code_assets_are_rated` |
| Harvest-now-decrypt-later rule, eight context cases for encryption; signatures low unless long-lived; "purpose only" basis stated | `test_the_harvest_now_decrypt_later_rule_for_encryption` (8), `test_a_signature_is_low_unless_it_protects_a_long_lived_artefact`, `test_without_context_confidentiality_uses_are_medium_and_say_the_basis_is_the_purpose_only` |
| Migration path by purpose | `test_the_migration_path_matches_the_purpose` |
| In the pipeline result, deterministic, in the CBOM (schema-valid), in the ontology (vocabulary 0.4.0) | `test_the_rating_is_deterministic_and_part_of_the_pipeline_result_and_the_cbom`, `test_the_rating_is_valid_ontology_data` |
| Register unchanged | `test_register_severities_are_untouched_the_rating_never_reaches_scoring`: `core/crypto_exposure.py` imports no agent, scoring or model module; `agents/actuary.py` and `core/priority.py` do not mention it; a real pipeline run with RSA in the code produces exactly the actuary's scores (8, 5, 5, RPN 200) |
| Route | `test_the_exposure_route_serves_the_latest_stored_ratings` |
## Not verified
The weights (long-lived +1, internet +1, short-lived and offline −1) are a first rule for the engineer to tune after pilots; nothing validates them against real data. There is no inventory screen in the front end, so the rating is shown through the API, the CBOM and the ontology only. Self-review only.
## Release notes
New result key `crypto_inventory.quantum_exposure`; new route; vocabulary 0.4.0. Rollback: revert.
