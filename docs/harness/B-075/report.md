# B-075 report
Tests: tests/test_b075_pr_fast_path.py (10); full suite passes. Four of five criteria proven. Not proven: criterion 5 (recorded repository, one-file change, within the agreed budget): the paid B-073 recording does not exist and the number is not agreed. Unverified: a real pull request with a real model; dependents beyond the fetched batch of a large repository are not found (the comment does not say so for that case, only for unsupported languages and the cap). Self-review only.
Rollback: send depth "full" (or revert); the added column is ignored by the previous release.
