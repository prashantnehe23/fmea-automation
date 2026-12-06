# B-074 report
Tests: tests/test_b074_parallel_batches.py (13 cases); full suite passes (1406).
Measured (fake model, 0.4 s per call, 5 batches): sequential 2.00 s, parallel 0.40 s, 5.0x. Order: with the first batch slowest, batches finish out of order and the pipeline's findings, controls, risks, remediations, validations and linkage equal the sequential run field by field.
Unverified: a real paid scan; the B-073 recorded scan of a real repository does not exist yet (engineer task), so the speed-up is on a fixture. Chunk loops of root cause, actuary and validator left sequential (not measured to matter). Self-review only.
Rollback: set FMEA_BATCH_CONCURRENCY=1 (runs inline as before) or revert.
