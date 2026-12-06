# B-071 report
Tests: tests/test_b071_checkpoints.py (17 cases); full suite passes. Resume is exercised through real jobs (`scan_jobs.submit` / `resume`) with the real pipeline and scripted agents, and once through the HTTP route.
Unverified: a resume against a real provider and a real large scan; the UI has no resume button (B-095); a stored previous-release database (B-058). Self-review only.
Rollback: revert; the table and the three job columns stay and are ignored by the previous release.
