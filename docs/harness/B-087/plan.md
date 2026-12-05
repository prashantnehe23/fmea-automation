# B-087 part 1 — plan (all done)
- [x] T1 vocabulary + `VERSIONS.lock` + loader/digest — `tests/test_ontology.py` (version-lock, self-consistency, provisional, sources)
- [x] T2 validator — negative tests (16 parametrized), accepts fixture
- [x] T3 `finding_uri` / `entity_uri` seam (`TODO(B-061)`) — stability and no-identity tests
- [x] T4 serializers (triples, Turtle, JSON-LD) — determinism, shape, empty input
- [x] T5 TBox change leaves instances unchanged; TBox/ABox directory test
- Verify: `python -m pytest tests -q`

## Part 2
- [x] T6 `finding_uri` on B-061 ids; `tests/test_ontology.py`
- [x] T7 registry/scan export + determinism + parse — `tests/test_ontology_export.py`
- [x] T8 measure, then linear serializers — numbers in report
