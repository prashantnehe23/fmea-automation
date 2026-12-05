# B-088 — plan (done)
- [x] T1 vocabulary 0.5.0 (`dependsOn`, `implementedBy`, `externalId`, `catalogSource`, `catalog.classes`, `degree_cap`) + lock line
- [x] T2 `core/catalog.py`: mint, gate, triples, resolve, linking — `tests/test_b088_catalog.py`
- [x] T3 `core/inventory_import.py`: CSV and JSON, rejection log, limits — fixtures in `tests/fixtures/catalog/`
- [x] T4 `core/entity_graph.py`: degree cap — auth-middleware fixture
- [x] T5 tables `inventory_entries`, `inventory_rejections` and routes `POST/GET /api/portfolios/{id}/inventory` (`ci_config` / `read`)
- [x] T6 documents: ADR-040 amendment, threat model TB-17, statement C15, backlog
- [x] T7 the two tables are migration 4 (B-062) with an upgrade test from version 3
- Verify: `python -m pytest tests -q`
