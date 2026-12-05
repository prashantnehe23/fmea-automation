# B-060 report
Tests: tests/test_b060_scan_jobs.py (17); full suite passed locally. Self-review only.
Unverified: frontend (no queue/cancel UI), live model, several processes (the pool is in-process by design). Release: new table created on first use; env FMEA_SCAN_WORKERS / FMEA_SCAN_QUEUE / FMEA_PR_CHECK_WORKERS optional. Rollback: revert (table unused). Monitor: failed jobs with error_stage, queue-full 429s.
