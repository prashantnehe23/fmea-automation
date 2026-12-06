# ADR-043: Scan Stage Checkpoints and Resume

**Status:** Accepted (engineer, 2026-12-06; answers under Decided)  **Date:** 2026-12-06  **Backlog:** B-071 (consumed by B-075 and B-076)  **Builds on:** [ADR-042](ADR-042-scans-as-durable-jobs.md) (jobs, atomic end-of-scan commit, restart fails jobs), [ADR-036](ADR-036-model-call-record-and-replay.md) (replay makes the tests possible), B-074 (batches run together and finish independently), B-063 (spend ceilings), B-064 (project membership)

## Context
A scan keeps every stage's output in memory and writes to the database once, at the end (ADR-042 decision 8). A failure after the surveyor and saboteur loses that paid work: the scan cut off on 2026-12-02 lost 833 s of model output (telemetry run `db31dde4`). ADR-042 records the failure and, on restart, marks the job failed ("Start it again") without resuming. The job row already keeps the scanned source (`scan_jobs.source_text`, cleared after the retention period `source_retention_days`) and the workspace (`workspace_json`), so a failed job holds everything needed to run again except the stage outputs.

## Decision (proposed)
1. **Run state is kept apart from results.** A new table `scan_checkpoints(job_id, stage, key, inputs_hash, output_json, created_at)`, primary key `(job_id, stage, key)`, created by migration 6 (B-062). `scans`, the scenario registry, lifecycle events and the learning memory are untouched until the final commit of ADR-042, so a checkpoint is never a finding anyone can see.
2. **What is checkpointed (the unit).** One row per finished call group, through one helper `core/checkpoints.py::resumable(stage, key, compute, type)`: it returns the stored output when a row exists for this job, stage and key with the same inputs hash, otherwise calls `compute()` and stores the result. Keys: `""` for a stage with one result (paths, root cause chunks as `chunk:N`, crypto, actuary chunks, validator chunks, judge); `batch:N` for the three batch stages (surveyor, saboteur, controls), which B-074 runs together and which finish on their own; `finding:N` for SRE, whose loop is per finding. A single model call (the saboteur's list) is never saved item by item. The merge steps (`merge_contexts`, `merge_failures`, `merge_linkage`, cap, score application) are cheap and run again on the loaded outputs, so a resumed scan goes through the same code as an uninterrupted one.
3. **Stages come from `STAGES`, not a second list.** `resumable` asserts `stage in partial_result.STAGES`, like `ScanProgress.enter`. A new stage (lane N's `linker`, B-079c, between validator and registry) is checkpointed by wrapping its call in `resumable("linker", …)`; no table, route or test list changes. The `registry` and `eval` stages are the final commit and are never checkpointed.
4. **Resume only on identical inputs.** `inputs_hash` = SHA-256 over: the code fingerprint (and batch split), the model name and provider, `scope`, the locked scenarios as they stand at the start (finding id, name, scores, state), the discovery mode, the finding cap, the business context and learning context text, and the settings that change prompts. It is computed once at the start of a run. On resume the pipeline recomputes it: equal means stored outputs are used; different means **all this job's checkpoints are deleted and the scan starts from the beginning**, and the job says why ("inputs changed since the failed attempt: model").
5. **Resume is an explicit action on the same job.** `POST /api/scans/{id}/resume` (permission `scan`, project member; added to `POLICY` and `PROJECT_SCOPE` with the enumerating tests) re-queues a job in state `failed` or `cancelled` that has checkpoints and kept source. The job keeps its id (ADR-042: one id), goes back to `queued`, and records `attempt` (starts at 1; +1 per resume) and `resumed_from_stage` (the first stage with no complete checkpoint). The job's result and `GET /api/scans/{id}` fields gain `resumable`, `attempt`, `resumed_from_stage`. **Nothing resumes automatically**, not even after a restart: restart still fails the job (ADR-042 decision 7) but now reads "…Start it again, or resume it from stage X" when it is resumable. Automatic resume would spend money nobody asked for.
6. **Not resumable:** a job that completed (including a budget-stopped partial result, which is `completed`); a `pr_check` job (short, synchronous, `persist=False`); a job whose source was removed by retention or whose project was deleted. Resuming a job twice, or while it is queued or running, is refused with 409; resuming after a second failure works again and continues from what is stored.
7. **Spend.** A resumed attempt runs under a fresh scan ceiling and the same daily ceiling (B-063): the checkpoints already paid for are not paid again, and a ceiling that stopped the first attempt does not stop the second before it starts. `cost_usd` on the job adds up across attempts.
8. **Retention and privacy.** Checkpoints hold findings and evidence quotes, so they are treated exactly like `source_text`: same retention period (`source_retention_days`; 0 means no checkpoints are written at all), same access (project membership), removed with the job. They are **deleted at once when the job completes** (the result is the record) and when the job is cancelled by a hash mismatch. A purge of expired sources deletes their checkpoints in the same statement.
9. **Atomicity.** A checkpoint is written in its own small transaction when its unit finishes, after the model call returns and before the next starts. A crash between the call and the write repeats one unit, never skips one. The final commit (ADR-042 decision 8) is unchanged and the only writer of the registry and lifecycle, so resuming twice cannot duplicate findings or scan rows: the commit runs once, for the attempt that finishes, and checks `result_scan_id` is empty.

## Alternatives considered
- **Memoise model calls (a persistent call cache keyed by the prompt hash, as replay does).** Smallest code, no change to the pipeline. Rejected as the main mechanism: prompts embed earlier outputs, so one different byte upstream misses everything after it; it stores prompts (which contain the code) rather than outputs; and "the surveyor is not called again" would depend on prompt determinism instead of a recorded fact. It stays the right tool for tests (B-073).
- **Pickle the whole `ScanProgress.state` after each stage.** Simple; couples the stored format to class layout, is unsafe to load, and cannot hold a half-finished parallel stage (the point of B-074 batches).
- **Stage-level only (no batch or finding keys).** Simpler; a scan that dies in the 8th of 10 saboteur batches repeats all ten, the most expensive stage. Per-batch costs one extra key and is what the backlog scope names.
- **Resume as a new job pointing at the failed one.** Cleaner history, but two ids for one scan, against ADR-042; the attempt counter on one job is enough.
- **Automatic resume on restart.** Convenient; spends money without a request, and a crash loop would spend repeatedly. Left as a later setting if wanted.

## Consequences
- The pipeline's stage bodies get one wrapper call each; `ordered_map` items are wrapped per batch, so a stage that fails in one batch keeps the finished ones.
- The jobs table and API grow three fields and one route; the frontend resume button is a follow-up (the queue and job list UI is B-095).
- Disk: one JSON per unit, deleted on completion; a failed job holds a few MB until retention.
- A resumed scan on a deterministic model equals an uninterrupted one (tested); with a live model the stages already done keep their earlier output, so the findings are the earlier attempt's, not a fresh draw.
- Model or prompt changes (a release in between) are caught only if they are in the inputs hash; the hash includes the pipeline's prompt version string, bumped when a prompt changes.

## Questions for the engineer
1. **Per-batch checkpoints** (decision 2) for surveyor, saboteur and controls, and per finding for SRE, or stage-level only?
2. **Manual resume only** (decision 5), or also a setting for automatic resume after a restart?
3. **Cancelled jobs resumable** (decision 6), yes or no? (Recommended yes: cancel is often "not now".)
4. **Spend on resume** (decision 7): a fresh scan ceiling per attempt (recommended), or one ceiling across all attempts of the job?
5. **Budget-stopped partial scans** are not resumable here. Should a follow-up item let a raised ceiling continue them?

## Decided (engineer, 2026-12-06)
1. **Per-unit checkpoints:** batch, chunk and finding, as proposed.
2. **Manual resume only**, with no automatic setting.
3. **Cancelled jobs are resumable.**
4. **A fresh per-scan ceiling for each attempt**; the daily ceiling still applies and `cost_usd` sums the attempts.
5. **Continuing budget-stopped scans after the ceiling is raised is out of scope** (the anchor raises it as a possible backlog item).

## As built (B-071, 2026-12-06)
- The inputs are recorded as one row (`stage = '_inputs'`) holding a digest per input name, not as a hash column on every row: a mismatch can then name what changed ("start: inputs changed (model, scope)"). The prompt version is a digest of the `agents/*.py` source, so it needs no manual bump.
- For a job to be resumable after a crash or a restart, its source, workspace and run arguments are saved on the job row **when it starts running** (only with source retention on, never for PR checks), not only when it ends. This departs from ADR-042's "the code is not stored while a job runs" for the same data and the same retention period the finished job already uses; with retention 0 nothing is stored and nothing is resumable.
- The job's body is built from plain values by `api/scan_body.py`, so a resume builds the same body from the stored run arguments.
- The first stage a resume continues from is the job's `error_stage` (else the latest stage with a stored unit).
