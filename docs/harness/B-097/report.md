# B-097 report
Tests: tests/test_b097_spend_by_key_owner.py (10) and frontend SpendLimits.test.jsx (8); full backend and frontend suites pass; `npm run build` passes.
Unverified: a real platform deployment; the confirmation flow in a browser (component tests only); the meter's running-scan bar updates at stage boundaries (job cost is written per stage), not per call. Self-review only.
Rollback: revert; the two new job columns are ignored by the previous release. Setting FMEA_KEY_OWNER back to customer (the default) restores the old behaviour.
