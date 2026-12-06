# B-079 plan
## Phase (a) vocabulary 0.6.0
- [x] Tests first in `tests/test_ontology.py`: final trust-boundary vocabulary, chain fixture accepted, edge without evidence/confidence rejected, referenced-only edge rejected, malformed chain triples rejected, byte-stable Turtle. Verify: `pytest tests/test_ontology.py`.
- [x] Vocabulary + `required` check + lock line + README/ADR notes.
- [x] Full suite: `pytest tests`.
## Phase (b) Go in the code index: todo
## Phase (c) linker stage: todo (waits for B-074)
## Phase (d) export, diagram, remediator ranking: todo

## Phase (b) Go in the code index (done)
- [x] Tests first (`tests/test_b079b_go_index.py`, 8 failed before): symbols with receiver type, field-based call edges, net/http + gin + echo entry points with group prefixes, sinks, broken input.
- [x] `core/code_index.py` Go support; `requirements.txt` pin; ADR-025 addendum; README.
