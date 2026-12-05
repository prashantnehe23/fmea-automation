# B-061 design (ADR-041)

## Context map
- **Producer:** `workflows/fmea_pipeline.py::run_fmea` builds parallel per-finding lists (failures, controls, risks, root_causes, remediations, validations, linkage) and keys them by `failure_mode`.
- **Registry:** `memory/scenario_registry.py` + `memory/db.py::scenarios` (UNIQUE name per project), `finding_events`, `adjustments`, `chat_proposals` all keyed by name.
- **Readers:** `api/routers/remediation.py` (fix, decision), `api/routers/findings.py` (list, state), `api/routers/scoring.py` (adjust), `api/routers/imports.py` + `core/sarif.py` (export), `core/chat.py`, `core/pr_check.py`, `core/priority.py`; frontend `api.js`, `App.jsx`, `FindingsPage`, `RemediationPage`, `ScoringPage`, `FindingChanges`, `ChatPanel`.
- **Stored data:** `scan_snapshots.findings_json`, `workspace_store` JSON cache (no ids before this change), registry rows.

## Design (maps to criteria)
| Criterion | Part |
|---|---|
| ADR accepted | ADR-041 |
| Same name, own children | registry matching one-to-one by row (`assign_finding_ids`); children stamped by position with the finding's id; fix route finds finding and plan by id |
| Rename keeps id/children | the pipeline's existing canonicalisation (identity/embedding match) picks the registry row; the row's `finding_id` is reused |
| Same id across scans; routes ids only | `finding_id` stored on the row, reused on match; `FixRequest.finding_id`, state and adjust routes take ids, a name gives 422 |
| Old snapshots load with ids | `core.findings.ensure_finding_ids` on every snapshot/cache read, deterministic, same function as the table backfill |
| Table rebuild | `get_db` guarded rebuild of `scenarios` |
| SARIF | `export_sarif` |
| B-087 import | `core.findings.finding_id_for` / `finding_uri_token` |

## Blast radius
Models gain `finding_id: str = ""` (additive). DB: `scenarios` rebuilt; `adjustments`, `finding_events`, `chat_proposals` gain `finding_id` (ALTER, nullable, backfilled by name→row). Route contract change (breaking, accepted). Frontend updated in the same change. Cached results and snapshots are not rewritten; ids attach on read. Rollback: revert the commit; the extra columns are ignored by old code, but the rebuilt `scenarios` table lacks the old name-unique constraint (old code's `INSERT OR IGNORE` would then insert duplicates by name: documented in release notes).

## Expensive-to-reverse decisions
Id format and seed rule: decided in ADR-041.
