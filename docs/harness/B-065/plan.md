# B-065 — plan (all done except the engineer's review)
- [x] T1 `model_data_block` and the prompt sites; failing test first against the old prompts — `tests/test_b065_model_text_in_prompts.py` (4 tests; fails on the old prompts, passes now)
- [x] T2 saboteur routes (system map, locked, previously fixed, learning patterns and chains) and chat summary
- [x] T3 `docs/THREAT-MODEL.md` with checked citations — `tests/test_b065_threat_model.py`
- [x] T4 tests for statements nothing else proved: front end raw HTML, environment key on disk, telemetry columns, CBOM key bytes, outbound connections
- [x] T5 `docs/CUSTOMER-DATA-FLOW.md` and the landing-claims table with its test
- [ ] T6 engineer review of the statement; decision on landing wording (L2, L5)
- Verify: `python -m pytest tests -q`
