# B-090 — plan (done)
- [x] T1 failing tests first (7) — `tests/test_b090_no_plaintext_keys.py`
- [x] T2 `encrypt` refuses; routes 409; health lists plaintext keys
- [x] T3 conftest test key; benchmark runner throwaway key; two tests that modelled the old behaviour rewritten to the new one (`test_deployment`, `test_repo_access`), intent kept (migration, health)
- [x] T4 documents: README, threat model (G-3 closed), customer statement C4/C5
- Verify: `python -m pytest tests -q`
