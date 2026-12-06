# ADR-044: Spend Limits by Key Owner, Cost Prediction, Warnings and Continuing Budget-Stopped Scans

**Status:** Accepted (engineer, 2026-12-06; answers under Decided)  **Date:** 2026-12-06  **Backlog:** B-097  **Builds on:** B-063 (spend ceilings, `core/budget.py`, partial results), [ADR-042](ADR-042-scans-as-durable-jobs.md) (jobs and events), [ADR-043](ADR-043-scan-stage-checkpoints-and-resume.md) (checkpoints and resume), `core/estimate.py` (B-028 phase 0), [ADR-026](ADR-026-deployment-model.md) (one install, one organisation)

## Context
B-063 gives every scan, request and project-day a ceiling, and stops a scan at the stage boundary with a partial result (B-094 shows it). Four gaps remain, and the engineer's answer to each depends on who pays for the model:
- **Who may change a ceiling.** Today any administrator may set any value (`PUT /api/settings/spend`). That is right when the customer pays with their own key and wrong when the platform provides the model.
- **No estimate before a scan starts** for pasted code (the GitHub preview shows one, `core/estimate.py`), and nothing makes the person confirm it.
- **No warning while spend approaches the ceiling:** the person sees the stop, not the approach.
- **A stopped scan cannot be finished.** The partial result is `completed` with `budget_reached`, its checkpoints are deleted on completion (ADR-043 decision 8), so a rescan pays for everything again.

## Decision (proposed)
1. **Key-owner mode: one value per install, set by the operator, not by users.** `key_owner` is `platform` (the model is provided by us) or `customer` (the customer's own key: BYOK and enterprise, which behave the same). It comes from the environment variable `FMEA_KEY_OWNER` (default `customer`, which is today's behaviour), so no route, setting or user can change it; `GET /api/settings/spend` reports it. Alternatives: [below](#alternatives-considered). A hosted multi-organisation service would need the mode per organisation; ADR-026 is one install, one organisation, so that is not built here.
2. **Platform mode: hard ceilings.** `FMEA_PLATFORM_CEILING_SCAN_USD`, `_REQUEST_USD` and `_DAY_USD` (defaults proposed under Questions) are the upper bound of every ceiling. `default_ceiling()` returns `min(setting, hard)`; `PUT /api/settings/spend` refuses a value above the hard one (HTTP 422, plain message naming the limit) and accepts lower ones; a request's `max_spend_usd` can only lower, as now. Nobody, administrators included, can exceed the hard value.
3. **Customer mode: administrator-set ceilings.** The existing three settings, changed by administrators only (the `settings` permission), applied as today. No hard value.
4. **Cost prediction before the scan starts (both modes).** `POST /api/scan/estimate` (code, discovery, max findings) and the existing GitHub preview return one object: `usd` (typical), `usd_max`, `calls`, the model, the ceiling that will apply and the project's spend left today. It builds on `core/estimate.py` (four calls per batch, the shared calls, two remediation calls per finding, from batch bytes and the model's rates) and adds a **calibration factor**: the median of `actual / estimate` over the project's last five completed scans (spend from `spend_log`, estimate recomputed from the stored batch sizes), 1.0 with fewer than two; the response shows both the raw and calibrated figures. It stays an estimate, never a promise.
5. **Confirm before start.** In platform mode a scan request must carry `confirmed_estimate_usd` equal to (within 10% of) the prediction the person saw; without it the route returns HTTP 409 with the prediction and starts nothing. The UI shows the prediction and a Start button. In customer mode confirmation is not required (CI, scripts and the PR check keep working) and the UI shows the same prediction as information. The PR check is not affected in either mode.
6. **Warnings at 70%, 80% and 90%.** The scan's `Tracker` (B-063) fires a callback when `spent / limit` first crosses each of the three thresholds (once each, under the tracker's lock, so parallel batches (B-074) cannot fire one twice). The job publishes `{"stage": "budget_warning", "percent": 70|80|90, "spent_usd", "limit_usd"}` on its broker (SSE, ADR-042) and appends it to a `budget_warnings` list on the job row, so a person who attaches later (or reloads) still sees it. The limit is the ceiling actually in force: the smallest of the scan ceiling, the request's lower ceiling and what is left of the project's day. The thresholds are constants, not settings.
7. **Usage meter in the UI.** `GET /api/usage` returns, for the signed-in person's visible projects, today's spend against the day ceiling and, for a running job, spend against its scan ceiling, with the thresholds. The header shows a slim meter (neutral below 70%, amber from 70%, deeper amber from 80%, red from 90%, never colour alone: the percentage and "limit approaching" text accompany it), in the manner of Claude's usage display. Frontend test with Vitest (ADR-031).
8. **Continuing a budget-stopped scan: the same job, using the checkpoints.** A job that ended `completed` with `budget_reached` keeps its checkpoints (they are deleted on completion only when the scan finished) and becomes resumable: `POST /api/scans/{id}/continue` re-queues it exactly like a resume (ADR-043 decisions 5 to 9: same job id, `attempt` + 1, finished units not repeated, one final commit, one scan row). Rules by mode:
   - **Customer:** an administrator raises the ceiling in settings first; the continuation may spend up to the new ceiling **minus what the job already spent** (the ceiling is per scan, so it is cumulative across the job's attempts here, unlike a failed scan's retry in ADR-043 decision 7).
   - **Platform:** the same cumulative rule against the **hard** per-scan limit: continuing is possible only for what is left of the hard limit, and refused (HTTP 409, plain message) when none is left. The daily ceiling applies in both modes and a spent-out day refuses the continuation (429).
   - The result of the continuation replaces the partial one (`budget_reached` false when it finishes) and gives the findings of an uninterrupted run on a deterministic model, because the units are reused.
9. **Audit.** Ceiling changes are already recorded (`spend_ceiling_changed`); a refused change above the hard value and each continuation are recorded as events with who and the amounts.

## Alternatives considered
- **Derive the key owner from where the key came from** (environment variable = platform, entered in Settings = customer). No new setting, but an enterprise operator also puts its own key in the environment, and a platform operator would lose its hard limits the day an administrator saved a key in the UI. A stated mode is clearer.
- **A mode setting an administrator can change.** Then the administrator of a platform deployment could lift the hard limits: the control belongs to the operator.
- **Per-user or per-organisation plan field.** Needed for a hosted multi-tenant service; out of scope with one install, one organisation (ADR-026), and no accounts or plans exist to attach it to.
- **Warnings as settings (choose the percentages).** More flexibility, more surface and tests; three fixed thresholds are what was asked.
- **Prediction by a model call.** Costs money before the person agreed to spend any; the byte-based estimate with a calibration from past scans is free and testable.
- **Continuation as a fresh scan with a result cache** (replay the model calls by prompt hash). Rejected in ADR-043 for the same reasons.
- **A fresh ceiling for each continuation (as for failed scans).** For a platform key a person could repeat continuations and pass the hard limit per scan; the day ceiling would be the only bound.

## Consequences
- Settings: `GET /api/settings/spend` adds `key_owner` and `hard`; the settings screen disables values above `hard` in platform mode. Environment variables `FMEA_KEY_OWNER` and the three `FMEA_PLATFORM_CEILING_*` join the deployment documentation (`docs/RUNBOOK-UPGRADE.md` and the deployment guide).
- New routes: `POST /api/scan/estimate`, `GET /api/usage`, `POST /api/scans/{id}/continue`; each goes into `POLICY` and `PROJECT_SCOPE` (B-064 tests enumerate them). Scan routes in platform mode gain the 409 until confirmed.
- `Tracker` gains a threshold callback; `scan_jobs` stores `budget_warnings`; migration 7 (or the next free number) adds that column. A budget-stopped job keeps source and checkpoints for the retention period (privacy: the same as ADR-043).
- The frontend gets the usage meter, the estimate/confirm step on the scan page and a Continue action on a budget-stopped result (B-094 notice).
- A person who is confirmed once and then scans a much larger repository is protected by the ceiling, not by the confirmation: the prediction is for the code sent in that request.

## Questions for the engineer
1. **Key-owner mode** by operator environment variable (decision 1), default `customer`: OK, or should it be a setting an administrator of the platform account can see but not change, or per organisation later?
2. **Hard defaults for platform mode** (decision 2): proposed per scan USD 2, per request USD 0.50, per project per day USD 10 (today's configurable defaults are 5, 1 and 25). Other numbers?
3. **Enterprise** behaves like BYOK here (administrator-set ceilings, no hard limit). Is a separate enterprise mode wanted (for example confirmation always required)?
4. **Confirm before start** (decision 5) is enforced by the server for the platform key only. Should it also be enforced when an estimate exceeds a share of the ceiling in customer mode (for example above 50%)?
5. **Continuation is cumulative against the ceiling** (decision 8): a platform-key scan stopped at the hard limit cannot be continued, and a scan the person limited to less than the hard limit can be continued up to it. Is that the intended meaning of "only within the hard limit"?
6. **Calibration** (decision 4) uses the project's last five scans; acceptable, or show only the uncalibrated estimate in this item?

## Decided (engineer, 2026-12-06)
1. The mode is one per install, set by the operator environment variable `FMEA_KEY_OWNER` (`platform` or `customer`, default `customer`). Per-organisation modes are a possible later item.
2. The hard platform ceilings come from operator environment variables (`FMEA_PLATFORM_CEILING_SCAN_USD`, `_REQUEST_USD`, `_DAY_USD`) with defaults of $2 / $0.50 / $10, so pricing can change without a release.
3. Enterprise is the same mode as BYOK (`customer`). In customer mode the prediction is always shown, and confirmation is required only when the estimate is above 50% of the per-scan ceiling. Platform mode always requires confirmation. The PR check is unaffected.
4. No separate enterprise confirm-always mode.
5. Continuation is cumulative against the ceiling (decision 8).
6. The prediction is calibrated from the project's last five scans, and both the raw and the calibrated figures are shown.

## As built (B-097, 2026-12-06)
- `core/budget.py`: `key_owner`, `hard_ceiling`, `effective_limit` (the setting, never above the hard value), `Warnings` (thresholds 70, 80, 90 once each under a lock, started per job through a context variable so parallel batches and continuations share it). `core/predict.py`: the calibrated prediction and the confirmation rule (the figure the person saw, within 10%).
- Routes: `POST /api/scan/estimate`, `GET /api/projects/{id}/usage`, `POST /api/scans/{id}/continue`; scan requests carry `confirmed_estimate_usd`; a missing or different confirmation is HTTP 409 on the paste route and an error event with the prediction on the GitHub route (the person confirms the figure for the files that will actually be scanned). `GET /api/settings/spend` adds `key_owner` and `hard`.
- Migration 7 adds `scan_jobs.budget_warnings` and `estimate_usd` (the raw estimate each scan started with, which the calibration compares with its cost).
- A budget-stopped job keeps its checkpoints; its continuation runs with the remaining ceiling (the per-scan ceiling minus what the job already spent) and warns against the whole job's spend.
- The header shows the meter, the scan page the confirmation and the warning, and a partial result a Continue button.
