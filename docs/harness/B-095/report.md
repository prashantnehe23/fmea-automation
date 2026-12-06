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
