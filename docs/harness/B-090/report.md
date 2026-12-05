# B-090 — report
**Outcome:** done. Full suite `1113 passed` (1106 before; 7 new).
## Evidence
| Criterion | Test |
|---|---|
| No plain text without a secret key | `test_without_a_secret_key_a_provider_key_is_refused_and_nothing_is_written`, `..._a_repository_token_...`, `test_the_routes_refuse_with_a_message_that_says_what_to_do` (409, names `FMEA_SECRET_KEY` and `python -m core.secrets`, never echoes the secret) |
| Existing plain-text keys reported, user told what to do | `test_existing_plaintext_keys_are_reported_by_health_with_what_to_do` (the key still works meanwhile), `test_existing_plaintext_keys_are_migrated_encrypted_when_a_secret_key_is_set` |
| Statement claim unconditional | C4 and C5 updated; citation test green |
Also green: environment keys still work without a secret key; with a secret key both are saved encrypted.
## Changed tests
`test_deployment.py::test_without_secret_key_keys_stay_plaintext_and_health_says_so` asserted the old behaviour and became `..._a_key_is_refused_and_health_says_so`. `test_repo_access.py::test_repository_tokens_are_encrypted_when_a_secret_key_appears_later...` seeds a legacy plain-text token directly (it can no longer be saved through `set_token`) and still checks migration and the unreadable flag. Nothing was skipped or weakened. `tests/conftest.py` sets a test secret key for every test; tests that exercise its absence delete it.
## Risk and rollout
Breaking for an install that saves keys without a secret key: it now gets a 409 with instructions. Keys already stored keep working and are listed in `/api/health`. The benchmark runner sets a throwaway key for its temporary settings. Rollback: revert the PR. Monitor: 409s on key save; `plaintext_keys` in health after upgrade.
## Not verified
The front end shows no special message for the 409 (it displays the API detail as for other refusals; not checked in a browser). Self-review only.
