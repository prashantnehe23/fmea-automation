# B-064 report
Tests: tests/test_b064_project_access.py (49 cases incl. the policy matrix over every path-scoped route); full suite passes. Mutation check: with the central check disabled 39 of them fail.
Unverified: browser; a real database copy; no UI. Self-review only. Rollback: revert; the added columns/table stay and are harmless to the previous release (it ignores them).
