# B-087 part 1 — report

**Outcome:** part 1 done. Part 2 (B-061 `finding_id` via `finding_uri`, determinism and export criteria on real registry data) stays open.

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

## Unverified
Real-registry export and rescans (part 2).
