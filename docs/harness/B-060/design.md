# B-060 design (ADR-042 Accepted)
Job = row in `scan_jobs` (memory/scan_jobs.py); manager core/scan_jobs.py: pools (main 2 workers + queue 20, PR slot 1), broker per job for SSE replay, cooperative cancel via core/job_context.py checked in `llm._create`, `recover()` at start-up.
Routes: POST /api/scan, /api/github/scan submit and stream (first event carries job_id); GET /api/scans/{id}, /events; POST /cancel; GET /api/scan/{id} alias; PR check route submits kind=pr_check and waits. Remediation reads result and code from the job. `scan_store` and the counter are gone.
End-of-scan: `db.transaction()` (shared connection for the thread; commit/close no-ops until the block ends); embeddings prepared before; errors become ScanCommitError(step).
Impact: every router that ran run_fmea; tests that patched `api.routers.*.run_fmea` keep working (run on a worker thread).
