# ADR-042: Scans as Durable Jobs with One Id and a Bounded Queue

**Status:** Accepted (engineer, 2026-12-05, with change 3 and the clarification to decision 5; answers under Decided)  **Date:** 2026-12-05  **Backlog:** B-060 (consumed by B-071 checkpoints, B-074 parallel batches, B-064 membership)  **Builds on:** [ADR-026](ADR-026-deployment-model.md) (one install, one organisation, SQLite), [ADR-001](ADR-001-persistence-layer.md) (SQLite), [ADR-036](ADR-036-model-call-record-and-replay.md) (replay makes the tests below possible)

## Context
Today a scan lives inside the request that started it (`api/routers/scan.py`, `api/routers/github.py`): `run_in_executor(None, …)` on the default thread pool, progress through an in-process queue, result written to the in-memory `scan_store` under an id from a process counter (`api/store.py::next_scan_id`). Consequences found in the design review (G1):
- **Three unrelated ids:** the UI `scan_id` (process counter, reused after every restart), the database `scans.id` (`db_scan_id`, set only when the registry write succeeds) and the telemetry `run_id` (a UUID made in `set_scan_context`). Remediation and results chat address the counter id, so after a restart an old id can point at a different scan.
- **A dropped connection hides a scan that is still being paid for;** a restart loses it. There is no queue, no cancel, no list of running scans, and no limit on concurrent scans (PR checks have their own per-project cap of 2, `core/pr_check.py`).
- **The end-of-scan writes are separate and some are swallowed** (`workflows/fmea_pipeline.py`: scan row, eval, registry, lifecycle, imported-finding marks; several sit in `except: pass`). A failure part-way leaves a scan row without its lifecycle, or the reverse, and the user is told nothing.

## Decision (proposed)
1. **One id: `scan_jobs.id`.** It is the id in every route, SSE event and UI reference (`GET /api/scans/{id}`). The `scans` table keeps the stored result (as now); the job row points at it (`result_scan_id`). The telemetry `run_id` is stored on the job so spans link to it. The process counter and `scan_store` are removed; remediation and chat read the stored result and sources from the database. The pre-existing `/api/scan/{id}` path is kept as an alias for one release.
2. **State lives in a SQLite table `scan_jobs`:** `id, kind (scan | github_scan | pr_check), state (queued | running | completed | failed | cancelled), workspace_id, owner_user_id, created_at, started_at, finished_at, stage, stages_done, cost_usd, budget_reached, run_id, result_scan_id, error_stage, error_message, cancel_requested`. Created idempotently in `memory/scan_jobs.py` (as `spend_log` was); **B-062 brings it into numbered migrations.** The request payload (the code) is **not** stored in the job row.
3. **A bounded in-process worker pool.** `FMEA_SCAN_WORKERS` (default **2**) jobs run at once; up to `FMEA_SCAN_QUEUE` (default **20**) wait in `queued`; the next submit gets HTTP 429 with a plain message ("The scan queue is full; try again when one has finished"). SQLite and one container (ADR-026) are why the pool is small and in-process: no broker, no new dependency. The PR check's per-project cap stays on top.
4. **Submit returns at once; the stream only watches.** `POST /api/scan` and `POST /api/github/scan` create the job and keep today's SSE shape for the existing UI: the first event now carries `job_id`, then progress, then `complete`. **Closing the stream no longer cancels anything.** `GET /api/scans/{id}` returns state, stage, cost, and the result once done; `GET /api/scans/{id}/events` re-attaches an SSE stream (replaying current stage from the job row, then live events from an in-memory broker). `ScanProgress` (B-063) is what feeds the job: each `enter(stage)` updates `stage`/`stages_done`/`cost_usd` and publishes the event.
5. **Budget-stopped scans are `completed`** with `budget_reached = true` and the partial result of B-063 stored as the job's result, so it can be fetched later; it is **never** written to the scenario registry, the file cache, learning memory or the project's stored snapshot (B-063). The daily-ceiling refusal happens at submit (no job is created; HTTP 429 with the same plain message).
6. **Cancel.** `POST /api/scans/{id}/cancel` sets `cancel_requested`; a queued job becomes `cancelled` at once; a running job is stopped **cooperatively at the model-call seam**: `core/llm.py::_create` checks the flag before every attempt (next to `budget.check_before_call()`) and raises `ScanCancelled` (a `BaseException`, like `BudgetReached`, so agents that catch `Exception` cannot swallow it). So no further model call starts; the one in flight finishes and is paid for. The job ends `cancelled`, nothing is written to the registry.
7. **Restart: fail cleanly, do not resume.** At start-up every `running` or `queued` job is set to `failed` with the reason "The server restarted while this scan was running or waiting. Start it again." Queued jobs fail too, because their code was never persisted (storing source code for queued requests is a privacy cost this ADR does not take). **Resume from stage checkpoints is B-071** and builds on this table (it would add a `resumable` state); until then no result is ever attributed to a wrong id because ids are database rows, not counters.
8. **Atomic end-of-scan commit.** The scan row, eval, scenario registry, lifecycle events, imported-finding marks and the job's final state are written in **one SQLite transaction**: the db functions involved take an optional connection (`with db.transaction() as conn:`), the `except: pass` blocks around them go, and any exception rolls back everything and marks the job `failed` with `error_stage` naming the write that failed. Writes that cannot join a SQLite transaction (the file cache and learning memory) happen **after** the commit, and a failure there is logged on the job as a warning, not a rollback.
9. **PR check path.** *(Changed by the engineer, see Decided.)* A PR check is a job of `kind = pr_check` that runs on **its own reserved worker slot** (`FMEA_PR_CHECK_WORKERS`, default 1), not on the shared pool, with the same visibility, spend ceiling and daily ceiling; the HTTP request **waits for the job** (the CI action calls it synchronously with a 900 s timeout and expects the verdict in the response). The per-project cap stays. It writes no registry changes (`persist=False`, as now).
10. **Visibility (B-064).** Every job route goes through one function `can_view_job(user, job)`. Until B-064 it returns true for any user holding the `read` permission to match today's behaviour (any signed-in user sees any scan), and for `scan` it requires `scan`; B-064 replaces its body with project membership and returns **404, not 403**, for non-members. `owner_user_id` and `workspace_id` are on the row for exactly that.

## Alternatives considered
- **Keep the request-bound thread, only add cancel.** Smallest change; leaves a dropped connection stopping nothing and a restart losing the scan; no queue.
- **Job table with a persisted request payload so queued jobs survive restart.** Gives restart-safe queueing but stores source code in a second table; left for B-071 where checkpoints already need run state.
- **External queue (Redis/Celery, Postgres advisory locks).** Right for hosted multi-tenant, wrong for one install with SQLite (ADR-026); adds a service to operate and a dependency.
- **Process-per-job (subprocess/`multiprocessing`).** True isolation and hard cancel, but breaks the shared in-process counters (`ContextVar` usage, spend tracker, telemetry) and complicates SSE; revisit if cooperative cancel proves too slow.
- **Use `scans.id` as the job id** (create the scans row at submit): one table less, but `result_json` is `NOT NULL` and the row would hold half-written state; a separate job row keeps `scans` as results only.

## Consequences
- The UI id changes meaning: it is now stable across restarts and equals the job id. Frontend change: read `job_id` from the first event and keep the existing flow; **a reopen-progress view and a running-scans list are not built here** (proposed follow-up).
- Persisted job rows grow without bound; retention (like `retention_days` for sources) is a follow-up, not part of this item.
- Cancel is cooperative: a call in flight still completes and is paid for (criterion: stops within one in-flight call). With B-074's parallel batches, up to the concurrency limit calls may be in flight.
- Queued work is lost on restart (by decision 7); users resubmit.
- Cost shown on a running job updates at stage boundaries, not per call.
- The end-of-scan transaction touches `workflows/fmea_pipeline.py` (registry block) and several `memory/db.py` functions (they gain an optional connection argument). Lane N's pipeline work must be merged first; line-number citations in `docs/threat-model` tests (B-065) may need refreshing.

## Questions for the engineer
1. Defaults: **2 workers, queue of 20** (decision 3) — OK, or other numbers?
2. **Fail queued jobs on restart** (decision 7, no code stored) — OK, or must queued scans survive restart (then source storage for queued jobs, a privacy decision)?
3. **PR check waits on the shared pool** (decision 9) — OK, or keep PR checks outside the queue with their own cap?
4. Keep the old `/api/scan/{id}` path as an alias for one release (decision 1) — OK?

## Decided
Accepted by the engineer on 2026-12-05 with these answers:
1. **2 workers, queue of 20**, as proposed.
2. **Running and queued jobs fail on restart** with the plain message; no source is stored for them. As proposed.
3. **Changed: PR checks get a reserved slot, not the shared pool.** A full scan can run 20+ minutes and CI waits at most 900 s, so two long scans would starve CI. PR checks are still `scan_jobs` rows (`kind=pr_check`, same visibility, spend ceiling and daily ceiling) on their own worker slot (`FMEA_PR_CHECK_WORKERS`, default 1), with the existing per-project cap.
4. **The `/api/scan/{id}` alias stays for one release.**
5. Clarification: a budget-stopped partial result is the job's stored result and is never written to the registry, the file cache or learning memory.

## Implementation notes (B-060)
- The GitHub fetch phase (tree, README, file download) still streams from the request, before the job exists; the job starts at the pipeline. The daily-ceiling check happens before a job is created.
- The job's final row (state, result) is written right after the end-of-scan transaction commits, not inside it: the scan's own writes are atomic; a crash between the two leaves a job that a restart marks `failed` although its scan row exists (harmless, rerun).
- The embeddings that `register_new_scenarios` needs (model calls) are made **before** the transaction opens (`prepare_registration`), so no network call runs while the database write lock is held.
- A finished job keeps its code (`source_text`) only while source retention allows (purged with the other stored sources); remediation (`/api/remediate`) reads the result and code from the job.
- `scan_jobs` is created idempotently in `memory/scan_jobs.py`; **B-062** brings it into the numbered migrations.
