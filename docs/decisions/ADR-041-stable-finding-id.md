# ADR-041: Stable Finding Id Across API, UI and Child Records

**Status:** Draft (awaiting engineer)  **Date:** 2026-12-05  **Backlog:** B-061 (builds on ADR-019; consumed by B-087 / ADR-040, B-060, B-068)

## Context
ADR-019 gave findings an identity (`finding_identity`, a hash of the code quote) but only inside the scenario registry, and only as a matching aid. Everywhere else a finding is its **name** (`failure_mode`):
- routes take the name (`/api/remediate/finding`, `/api/remediate/decision`, `/api/workspace/{id}/findings/state`);
- controls, root causes, remediations, adjustments, chat proposals and finding events pair to findings by `failure_mode`, or by list position for old plans (`api/routers/remediation.py::_stored_fix_target`);
- the registry is `UNIQUE(workspace_id, failure_mode)`, so two findings with one name collapse into one row.

Tickets, pull requests, SARIF and the FMEA ontology (ADR-040: `fmea:` finding URIs derive from this id) would carry names into other systems. Names drift between scans and are not unique. Not every finding has an identity hash (quotes under 20 characters yield `None`; a duplicate quote leaves the newer finding without one).

## Decision (proposed)
1. **`finding_id` is minted once, when the finding is first registered, and stored on the registry row (`scenarios.finding_id`, unique per project). It is never recomputed.** Format `f_` + 16 hex chars of `sha256(workspace_id : seed)`, where `seed` is the ADR-019 `identity_key` if present, else the normalised first-seen name; a collision gets a numeric suffix in the seed (`#2`, …). URL-safe, deterministic for the same first input, and stable afterwards even if the name, the quote or the identity later change.
2. **One function in one place:** `core/findings.py::finding_id_for(workspace_id, seed)` mints; `core/findings.py::finding_uri_token(finding_id)` is what B-087 imports. Everything else reads the stored id.
3. **Same finding in two scans = same id**, because a later scan matches the registry row by the existing ADR-019 rules (identity, then name, then embedding) and reuses its id; an ambiguous match is never guessed (new id).
4. **Every finding and every child record carries `finding_id`** (failures, controls, root causes, remediations, adjustments, chat proposals, finding events, API responses, UI state). Child records keep `failure_mode` as display text.
5. **Routes take the id only** (`finding_id` in the fix, decision and state routes); a name is rejected with 422. Names are display text.
6. **Old data gets ids on read:** a stored snapshot without ids is filled in when loaded (matched to registry rows by name/position as today, ids minted for unmatched); registry rows get ids by a one-time backfill in `get_db`. No stored data is rewritten destructively.
7. **Two findings with one name** become two registry rows (the `UNIQUE(workspace_id, failure_mode)` constraint is replaced by `UNIQUE(workspace_id, finding_id)`).

## Alternatives considered
- **A. `finding_id` = the ADR-019 identity hash directly.** Simplest and fully derived, but `None` for short or duplicate quotes, changes when the quote changes (breaks "rename keeps id"), and is not project-scoped (the same code in two projects collides). Rejected as the sole source; used as the *seed*.
- **B. Database row id (`scenarios.id`).** Trivial and unique, but not URL-meaningful across installs, not reproducible on restore into a fresh database, and leaks counts. Rejected for the ontology use (B-087 needs export-stable URIs).
- **C. Random UUID per finding.** Stable and unique, but not reproducible: re-registering the same finding after a restore or a re-import gives a different id. Rejected.
- **D (proposed): minted once from a seed, stored.** Deterministic given the same history, stable when everything about the finding changes, project-scoped, always present.
- **Keep names, add id only to the API.** Leaves the same-name collision and child-pairing bugs (B-053) in place. Rejected.

## Benefits and trade-offs
- (+) Fixes same-name collisions and rename drift; ids are safe to put in tickets, SARIF and `fmea:` URIs.
- (+) One function and one stored column; no hash recomputation to drift.
- (−) The id is history-dependent: re-registering from scratch after deleting the registry gives new ids only if the seed differs (it does not for findings with an identity key or the same first name, so it usually reproduces).
- (−) A breaking route change: callers sending `failure_mode` get 422. The in-repo frontend is updated in the same change; there are no other known callers (B-015/B-016 integrations come later).
- (−) Schema change to `scenarios` plus a backfill; handled with the existing `ALTER TABLE` list pattern in `get_db` (B-062 will replace it with numbered migrations).

## Open points for the engineer
1. Accept the seed rule (identity key, else first-seen name)? 
2. Reject name-only calls immediately (proposed, matches the criterion "accept only ids") or accept both for one release?
3. Same-name duplicates in a scan: the pipeline today dedupes by name in the registry; splitting them is in scope here (criterion 2). Confirm.
