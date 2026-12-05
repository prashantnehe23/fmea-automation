# B-061 plan (test first; each task leaves the suite green)
- [ ] T1 `core/findings.py`: `finding_id_for`, `finding_uri_token`, `ensure_finding_ids`. Test: `tests/test_finding_id.py`.
- [ ] T2 DB: `scenarios` rebuild + `finding_id` columns + backfill; id-keyed state/identity/embedding/adjustment functions. Test: `tests/test_finding_id_migration.py`.
- [ ] T3 Models + pipeline: ids on failures and all children; one-to-one registry match; same-name split; cache-hit and snapshot read attach ids. Tests: same-name, rename, two-scan.
- [ ] T4 Routes: fix, decision, state, adjust by id; findings list returns ids; chat proposals carry ids. Tests.
- [ ] T5 SARIF export carries ids. Test.
- [ ] T6 Frontend: send/use ids. `npm test`.
- [ ] T7 Docs, BACKLOG, report, LOG.
