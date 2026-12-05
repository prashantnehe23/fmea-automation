# B-061 report

Design: [ADR-041](../../decisions/ADR-041-stable-finding-id.md) (accepted by the engineer 2026-12-05 with corrections A and B). Plan: [plan.md](plan.md), design record: [design.md](design.md).

## Verification evidence
- `python -m pytest tests -q` after merging `main`: **1016 passed** (baseline before the change: 951; new: 8 in `tests/test_finding_id.py`, 15 in `tests/test_b061_stable_finding_id.py`; the rest come from B-087 on `main`).
- `npm test` (frontend): **107 passed** (2 new in `findingId.test.js`); `npm run build`: built.

## Acceptance criteria
| Criterion | Evidence |
|---|---|
| ADR accepted | `test_ac1_the_adr_is_accepted` (status line); ADR-041 index row |
| Same-name findings keep own controls, plans, fixes | `test_ac2_...`: two findings named alike get two ids, two registry rows, own gaps/plans through a reordered rescan, and `_stored_fix_target` returns each its own failure and action |
| Rename to canonical name keeps id and children | `test_ac3_...` |
| Same id across scans; fix and decision routes take only ids | `test_ac4_the_same_finding_in_two_scans...`, `test_ac4_the_fix_and_decision_routes_accept_only_ids` (name gives 422; unknown id 404); state and adjust routes too (`test_ac4_the_state_and_adjustment_routes...`, `..._two_share_a_name`) |
| Pre-change scans load with ids | `test_ac5_...` on `tests/fixtures/b061/snapshot_before_b061.json` (and a cached result) |
| `scenarios` rebuild (correction A) | `test_ac6_...`: hand-built old-schema database keeps rows, adjustments, events, proposals; runs once; six simultaneous connections rebuild once; same-name rows allowed, repeated id ignored |
| SARIF carries id (correction B) | `test_ac7_...`, including the export route |
| One function for B-087 | `test_ac8_...`; `core/findings.py::finding_uri_token` |

## Review
Security: ids are validated by pattern at every route and used only in parameterised SQL; a model-written `finding_id` is blanked before ids are assigned; no secrets or dependencies changed. Self-review findings fixed: a second connection could rebuild an already rebuilt table (guard re-checked inside the write lock, tested with threads); chat resolved a duplicate name silently (now asks for the id). **The independent fresh-subagent review required by the harness was not run** (this session may not spawn agents unprompted); self-review only.
Minor, left: `core/pr_check.py` still compares findings by name; locked S/O/D of two same-name findings are shared (actuary looks them up by name); the chat model sees names; `get_current_severity` and `save_adjustment` still accept a name for callers without an id (`_only_finding_id`, unique names only).

## Not verified
Rebuild on a real install database (only hand-built old-schema databases); a real scan with a live model; browser check of the UI.

## Release notes
- **Breaking:** `POST /api/remediate/finding`, `/api/remediate/decision`, `/api/workspace/{id}/findings/state`, `/api/scoring/adjustment` take `finding_id` and reject a name (422). The bundled frontend is updated; there are no other known callers.
- **Migration:** automatic on first connection: `scenarios` rebuilt once, ids backfilled, `finding_id` added to `adjustments`, `finding_events`, `chat_proposals`. Back up `fmea.db` first (B-062 will add numbered migrations and backup).
- **Rollout:** deploy backend and frontend together.
- **Rollback:** revert the merge; old code ignores the new columns, but the rebuilt `scenarios` table has no per-name unique constraint, so old code could insert duplicate names; restore the database backup for a clean rollback.
- **Monitor:** HTTP 422 on the four routes (a stale browser tab sending names); duplicate-name findings appearing in the registry.
