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

## Phase (c1) chain_linker module (done; c2 pipeline stage waits for the engineer's answer on tag storage)
- [x] Tests first (`tests/test_b079c1_chain_linker.py`, fixtures `tests/chain_fixtures.py`).
- [x] `core/chain_linker.py`: `tag_chunk`, `match_edges`, `compose`, `chain_scores`, `link`.
- [ ] c2: stage "linker" in STAGES, `result["chains"]`/`result["chains_stats"]`, partial result, estimate (+1 call per 60 findings), progress label.

## Phase (c2) the "linker" stage (done)
- [x] Tests first (`tests/test_b079c2_linker_stage.py`, 14): stage position, result keys, spend stop before and inside the call, cancel, degrade, invalid answers, checkpoint resume, estimate, serialisation.
- [x] `STAGES` gains "linker" (after llm_judge, before registry); `workflows/fmea_pipeline.py::_link_findings`; `core/chain_linker.nodes_from/empty/link(unit=)`; `partial_result.build` keeps chains when the stage finished; `core/estimate.py` +1 call per 60 findings; front-end stage label.

## Phase (d) outputs (done)
- [x] Tests first (`tests/test_b079d_chain_outputs.py` 11, `frontend/src/__tests__/ChainDiagram.test.jsx` 5).
- [x] `chains_turtle`, `chain_weights`; route + both policy tables; remediator ordering and before/after; `ChainDiagram` in the scan view.
