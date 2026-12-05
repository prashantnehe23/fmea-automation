# B-088 — design (ADR-040, accepted 2026-12-05; B-087 done). Approved by the anchor 2026-12-05 (answers below); built.

Goal: stable gated URIs for every entity, an import of the customer's asset inventory as an ordered best-effort enricher, a resolver `resolve(event or code location) → URI` (the B-083 prerequisite), and a degree cap so a ubiquitous component cannot dominate the graph. Deterministic: no model, no network, no new dependency (stdlib `csv`, `json`). No pipeline edits (lane R is reworking it); nothing in the scan path changes. B-083 and B-081 are the consumers.

## Modules and data
- **`core/catalog.py`** (pure). `Catalog` holds entries `{uri, type, label, source, external_id}`. It is the only place that mints URIs (`mint(type, key)`), so a URI always has the type of its class and a deterministic id (hash of source, scope and key; never a raw string). `gate(triples)` splits triples into accepted and rejected: every entity-valued subject or object must be in the catalog with the type its predicate expects; rejected triples are logged with the reason, never stored. Sources: `registry` (projects, workspaces), `code` (components = source files of the project's stored scan, from `core/component_map.build_component_map`; code locations; findings by their B-061 ids; crypto assets), `inventory` (the customer's estate).
- **Inventory import `core/inventory_import.py`.** Two fixture formats, both generic and parsed with the standard library: a CSV (`id,name,class,environment,repo,path`) and a CMDB-style JSON (`{"result": [{"id","name","class","repo","path"}]}`). A class-to-ontology-type table lives in the vocabulary (`catalog_classes`: service → Component, database/bucket/queue → DataStore, secret store → Secret, network zone → TrustBoundary). A row whose class is not in the table, or that lacks an id or a name, is **rejected and logged and never becomes an entity**. Limits: 5 MB, 10,000 rows, field lengths capped, labels run through `sanitize_text`. Optional `repo` + `path` columns link an estate service to a code component by **exact** match only (`implementedBy`); a service with no exact match stays an estate entity with no code link, and is listed as such. No fuzzy matching anywhere.
- **Resolver `catalog.resolve(event)`.** Event keys for the fixture: `resource_id` or `service` (an inventory id), `file` and optional `line`, `repo`. Order: exact inventory id → its entity (and its code component if linked); else exact file path in the project's code → the code location (if a finding or asset sits on that file:line) or the file's component. Returns `{uri, type, via}`; an unresolved event returns `None` and is logged. Confidence is `exact` only; the correlation engine adds probabilities later.
- **Degree cap `core/entity_graph.py`.** Component edges come from the code index's resolved cross-file calls (`dependsOn`, weight = call count). Edges are accepted in weight order (ties by URI) while both endpoints are under the cap (default 25 per node, in and out); the rest are dropped and logged (`degree_capped`, node, dropped count). Deterministic. Fixture: an auth middleware called by 60 handlers keeps 25 edges, nothing else loses any.
- **Vocabulary 0.5.0** (+ `VERSIONS.lock`): predicates `dependsOn` (Component → Component), `implementedBy` (Component → Component), `externalId` (string), `catalogSource` (vocabulary code | registry | inventory); `catalog_classes` table. Classes unchanged.
- **Storage.** New tables `inventory_entries` (portfolio, uri, type, label, source id, repo, path, batch, imported_at) and `inventory_rejections` (batch, row, reason), `CREATE TABLE IF NOT EXISTS`; a re-import of the same id replaces that entry (same URI). Code entities are not stored: they are derived from the stored scan when the catalog is built. Routes: `POST /api/portfolios/{id}/inventory` (format, content; permission `ci_config`), `GET .../inventory` (entries, rejections, unlinked services). No route for `resolve` until B-083 has a consumer.

## Criteria map
| Criterion | Test |
|---|---|
| Every entity has a type and a catalog-gated URI | mint per class; `gate` rejects an unknown or mistyped entity and logs it |
| Two fixture inventory formats ingested; unmapped rejected and logged, never created | CSV and JSON fixtures with a bad class, a missing id, an over-long field; rejections persisted and listed; entity count unchanged |
| `resolve()` maps a fixture runtime event to the right code-location URI | event by inventory id and event by file:line |
| Degree cap | auth-middleware fixture |
| Report | `docs/harness/B-088/report.md` |

## Answers (anchor, 2026-12-05)
Q3 cap 25: yes. Q4 `ci_config`: yes. Q5: leave phase 1's CodeLocation URIs and record the gap. Q1 (per portfolio) and Q2 (which real CMDB export first) go to the engineer; building with per-portfolio scope and the two generic fixtures. Schema changes should use B-062's numbered migrations: not on main yet, so the two tables are in `_DDL` and are converted before the PR if B-062 lands first.

## Questions (as asked)
1. Inventory scope: **per portfolio** (my default: a customer is a portfolio) or install-wide?
2. The two fixture formats are generic, not a vendor's exact export. Which real CMDB shapes should come first (ServiceNow, a cloud asset export, a spreadsheet)?
3. Degree cap default 25 per node: OK?
4. Import permission `ci_config` (security engineer, admin): OK?
5. Phase 1's crypto triples use `CodeLocation` ids that are not project-scoped (hash of file and line only); the catalog's are scoped by project. I would leave phase 1 as is and note it, since the CodeLocation ids appear only in triples, not in the CBOM.
## Reversibility
Cheap except the URI scheme for code and estate entities (what B-083 will store against): ids are `hash(source, scope, key)` truncated to 16 hex characters, stable across scans.
