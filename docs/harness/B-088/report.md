# B-088 — report
**Outcome:** done. Python `1283` tests (36 new in `tests/test_b088_catalog.py`). Decided by the engineer (2026-12-05): per-portfolio scope; only the generic CSV and CMDB-style JSON until a pilot customer shows a real export.
## Evidence
| Criterion | Test |
|---|---|
| Every entity has a type and a catalog-gated URI | minted URIs carry their class and are stable per (source, scope, key) for 7 classes; an unknown type cannot be minted; every entry of a built catalog matches its URI type; the gate rejects an uncataloged subject or object, a mistyped object, a wrong subject type, an unknown predicate and a non-triple, each logged; the catalog's own triples validate and pass the gate |
| Two fixture formats ingested; unmapped rejected, logged, never created | CSV fixture (6 accepted; rows rejected for missing id, unmapped class, missing name, duplicate id); JSON fixture (class case-insensitive, markup stripped from a label, an unmapped class and a missing id rejected); a rejected row yields no entity; oversize, row-count, malformed and wrong-format files are refused whole; a long field rejects its row only; the route stores entities, logs rejections, and a re-import replaces rather than duplicates |
| `resolve()` maps a fixture event to the right URI | by inventory id to the linked code component (estate URI kept), by stack frame to the finding's code location, otherwise to the file's component; five non-matching events return None and are logged (no guessing) |
| Degree cap | 60 handlers calling one auth middleware keep 25 edges at that node, exactly 35 are dropped and logged, every other edge survives, order-independent; the cap applies in both directions and prefers heavier edges; default 25 is the vocabulary value |
## Security
Import is a new hostile-input boundary (threat model TB-17): size, row and field limits, labels sanitised, rejected rows never stored as entities, URIs hashed, `ci_config` to import. No model, network or new dependency (test proves the modules import none).
## Known gaps and limits
- B-080 phase 1 crypto `CodeLocation` URIs are not project-scoped (file and line only); the catalog's are. Recorded in ADR-040; unify when B-083 joins them.
- Linking an estate service to code is by exact file path only (a service whose path names a directory stays unlinked and is listed in the catalog log). Real CMDB export shapes are not yet known (engineer: a vendor format comes once a pilot customer shows theirs); the two formats are generic fixtures, not a vendor's export.
- A re-import adds and replaces; it does not remove entries missing from the new file.
- The catalog is built on demand from a stored scan and the stored inventory; no route exposes `resolve` until B-083 has a consumer. Per-portfolio scope is the engineer's decision.
- The two tables are migration 4; `test_a_database_at_version_3_upgrades_to_4_and_gains_both_inventory_tables` proves an existing database gains them and keeps its data.
## Release notes
New vocabulary 0.5.0, two tables, two routes, no pipeline change. Rollback: revert (tables stay unused).
