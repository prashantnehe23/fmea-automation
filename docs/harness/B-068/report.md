# B-068 report
Tests: `tests/test_b068_outcomes.py` (13), frontend `Outcomes.test.jsx` (4). Criteria are mapped to tests in the BACKLOG entry.
Also in this PR: the provider-block log is now debug (`core/llm_errors.py`), test in `test_b067_ops_and_agent_view.py`.
Not verified: a real browser, and real project history (there is no backfill; numbers start at zero).
Not done: the Overview findings count and navigation counts still include dismissed findings.
Ontology vocabulary 0.6.0 to 0.7.0 (lifecycle states now include dismissed; `VERSIONS.lock` line appended).
