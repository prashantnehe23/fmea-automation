# B-095 report
| Criterion | Evidence (`frontend/src/__tests__/ScanJobs.test.jsx`) |
|---|---|
| A queued scan shows as queued, a running scan shows its stage | 'shows a queued scan as queued and a running scan with its current stage', 'says queued, then which stage is running' |
| Cancelling calls the cancel route and the scan shows as cancelled; a refusal shows the API's message | 'cancels through the cancel route and shows the scan as cancelled', 'shows the API's plain message when a cancel is refused, and keeps the scan running' |
| Reloading during a scan reattaches and shows the result | 'reattaches to the project's running scan, shows its stage, and shows the result when it finishes', 'does nothing when no scan is running' (running scan only, see below) |
| A full queue shows the plain message | 'shows a plain message when the queue is full' (page), 'turns a 429 into its plain message...' (API layer, exact text) |
| Resume (B-071) | 'offers Resume for a failed scan the server says is resumable, and follows the resumed job to its result' |
Negative controls (each made at least one test fail): cancel call removed (2), 429 handling removed (1, after tightening the first assertion that had matched a substring), resumable lookup removed (1).
Full suites: vitest 139 passed; pytest unchanged.
**Not done, needs an API decision:** the criterion "reloading reattaches" is met for a RUNNING scan. After a reload a queued, failed or cancelled job has no id the UI can find (`/usage` returns only the running job), so a queued scan does not show and Resume is not offered after a reload. Left open in the backlog.

## Update 2026-12-06: reload listing built (engineer decision)
| Criterion | Evidence |
|---|---|
| The new route returns only id, state, stage (+ `resumable`), the project's queued and running jobs and its latest failed or cancelled job | `tests/test_b095_active_scans.py` (member view, latest-job rule, a later completed job hides an earlier failure, other projects and pull-request checks left out) |
| Policy tables; non-member 404, no sign-in 401, CI token 403 | `test_the_route_is_in_both_policy_tables_as_read_and_project_scoped`, `test_a_project_viewer_may_read_it_and_a_non_member_gets_404`, `test_signing_in_is_required_and_a_ci_token_is_refused`, plus the existing table-enumeration test |
| Reload re-attaches to a running or queued scan and offers Resume for a stopped one | vitest `ScanJobs.test.jsx` 'Reloading the page during a scan' (5) |
The 'Not done' item above is therefore done.
