# B-092 — report
**Outcome:** done. Python `1151 passed` (1142 before; 9 new in `test_b092_learning_and_record_guard.py`, plus two earlier counted changes); front end `109 passed` (2 new in `ScanPage.test.jsx`), build passes.
## Evidence
| Criterion | Test |
|---|---|
| Default on for a new project; visible and changeable per project | `test_a_new_project_has_learning_on_and_the_setting_is_visible`, `test_the_setting_can_be_turned_off_and_on_per_project_and_only_for_that_project`, `test_patching_other_fields_leaves_the_learning_setting_alone`, `test_a_scan_uses_the_projects_stored_setting_not_the_request` (request says on, project says off: off wins), `test_an_existing_database_gains_the_column_with_learning_on`, `test_the_code_comment_no_longer_calls_learning_opt_in`; front end: shows and changes the setting |
| Record mode refuses without the flag, with a plain message | `test_record_mode_without_the_development_flag_refuses_with_a_plain_message` (names the flag, public repositories, the quoting risk; nothing is recorded), `test_the_api_refuses_to_start_in_record_mode_without_the_flag`, `test_record_mode_with_the_flag_and_the_other_modes_are_unchanged` |
| Statement and threat model match | G-4 and G-7 closed; statement C13 and section 4; citation test green |
## Test infrastructure change
`tests/conftest.py` sets `FMEA_LLM_ALLOW_RECORD=1` for every test, because the record/replay tests record on purpose; the guard's tests delete it. Same pattern as the secret key in B-090. Nothing skipped or weakened.
## Not verified
The checkbox was exercised in component tests, not in a browser. The legacy Streamlit dashboard (`dashboard.py`) still has its own learning checkbox and writes the request value, which the scan routes now override from the project; it is slated for removal (B-069). Existing learning files are not deleted when a project turns learning off (nothing new is kept; stored files stay until removed). Self-review only.
## Release notes
Additive column with default on. New API field `customer_learning` on projects. Operators who record model calls must now set `FMEA_LLM_ALLOW_RECORD=1`. Rollback: revert. Monitor: start-up failures naming `FMEA_LLM_MODE`.
