# B-088 — plan (done)
- [x] T1 vocabulary 0.5.0 (`dependsOn`, `implementedBy`, `externalId`, `catalogSource`, `catalog.classes`, `degree_cap`) + lock line
- [x] T2 `core/catalog.py`: mint, gate, triples, resolve, linking — `tests/test_b088_catalog.py`
- [x] T3 `core/inventory_import.py`: CSV and JSON, rejection log, limits — fixtures in `tests/fixtures/catalog/`
- [x] T4 `core/entity_graph.py`: degree cap — auth-middleware fixture
- [x] T5 tables `inventory_entries`, `inventory_rejections` and routes `POST/GET /api/portfolios/{id}/inventory` (`ci_config` / `read`)
- [x] T6 documents: ADR-040 amendment, threat model TB-17, statement C15, backlog
- [ ] T7 convert the two tables to a B-062 numbered migration (B-062 is not on main yet)
- Verify: `python -m pytest tests -q`
