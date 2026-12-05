# B-087 — report (part 1 below; part 2 at the end)

**Outcome:** both parts done.

## Built
`docs/ontology/` (`fmea.vocab.json`, `README.md`, `VERSIONS.lock`), `core/ontology.py` (loader, validator, `entity_uri`, `finding_uri` seam with `TODO(B-061)`, triples/Turtle/JSON-LD), `tests/test_ontology.py` (42 tests), `rdflib==7.6.0` in `requirements-dev.txt` (test-only, engineer-approved), ADR-040 amendment. No B-061 code or API route touched; no catalog gating, resolver or degree caps (B-088).

## Evidence
Full suite: `993 passed` (951 before). `pip-audit -r requirements.txt -r requirements-dev.txt`: no known vulnerabilities.

| Criterion | Status | Evidence |
|---|---|---|
| Versioned as code, CI-gated | done (part 1) | `test_vocab_matches_the_latest_version_lock_entry`, `test_version_lock_versions_are_unique_and_increasing`. These prove the version-bump discipline; "changes only via PR" is a repository setting the tests cannot prove |
| Add root-cause domain, instances unchanged | done | `test_adding_a_domain_changes_no_instance_output` |
| Validation rejects type violations | done | `test_validator_rejects_type_violations` (16), `test_validator_rejects_malformed_terms`, `test_serializers_refuse_invalid_triples` |
| Registry export, byte-identical on rescans | **open (part 2)** | fixture determinism only: `test_serializers_are_byte_identical_for_identical_input_in_any_order` |
| Valid Turtle/JSON-LD | verified | rdflib parse + isomorphism tests |

## Review (fresh subagent) and resolution
- Important: trailing-newline URI hole produced invalid Turtle: fixed (`fullmatch`, tests). Well-formedness untested: fixed (rdflib tests, which then found a decimal/double mismatch between formats: fixed, Turtle emits doubles). Design drift (`/` vs `-` in URIs): design.md and ADR amendment updated.
- Minor fixed: lone surrogates, unhashable predicate, `is None` vocab default.
- Minor open: no cardinality or range limits (several severities, `line` of 0, empty strings); `load_vocab()` re-read per call and O(n·m) serializers (matters on a real registry, part 2); precondition/effect value naming mixes kebab and snake case, to align when ADR-037 is accepted.

## Release notes
Additive: new files only, no migration, no consumer yet. Rollback: revert the PR. Monitor: nothing at runtime.

## Part 2 (after B-061, PR #59)
**Built:** `finding_uri(finding_id)` uses `core.findings.finding_uri_token` (`TODO(B-061)` removed); `finding_triples`, `registry_triples`, `scan_triples` in `core/ontology.py`; `tests/test_ontology_export.py` (8 tests) runs the real pipeline with scripted agents (B-031 harness).
**Evidence:** full suite `1030 passed` (merged `main` with B-061). Registry and stored-scan export of every finding in all three formats; same-name findings get distinct URIs; scan and registry agree on identity; two scans on two independent databases give byte-identical triples, Turtle and JSON-LD; Turtle and JSON-LD parse to isomorphic graphs.
**Measurement (synthetic registry, seconds):** before: 1,000 findings Turtle 0.16, JSON-LD 0.15; 5,000 findings Turtle 6.9, JSON-LD 5.8 (quadratic: rows rescanned per entity). Fixed by grouping rows per subject once; after: 5,000 findings 0.12 each. `load_vocab` re-reads per call cost milliseconds and were left alone.
**Review of part 2 (fresh subagent), fixed:** registry export has no root-cause domain (rows carry none; documented, scan and registry compared field by field); scan export now parsed as RDF; rescan into the same registry tested; the performance claim has a test. Minor: linearization is beyond what a criterion names, kept because 5,000 findings took 7 s.
**Not built:** chains (none exist until B-079); child records beyond scores and root cause (remediation, evidence); cardinality/range limits (no criterion needs them; a new backlog item for the engineer if wanted).

## Unverified
Nothing for B-087's criteria. Chain export is exercised only when B-079 produces chains.
