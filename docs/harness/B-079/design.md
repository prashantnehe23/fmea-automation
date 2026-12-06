# B-079 design (phased; ADR-037 Accepted, amended 2026-12-06)

Phases: (a) vocabulary 0.6.0, (b) Go in the code index, (c) linker stage + path verifier + scoring (after B-074), (d) Turtle export, chain diagram, remediator ranking.

## Phase (a): vocabulary and schema predicates (this record)
- **Change:** `docs/ontology/fmea.vocab.json` 0.5.0 to 0.6.0; `VERSIONS.lock` line appended; `core/ontology.py::validate` gains a `required` check (a `ChainEdge` must carry `edgeFrom`, `edgeTo`, `hasEvidence`, `confidence`).
- **Vocabulary:** drop "provisional"; `trust_boundary` becomes `trust-boundary`; class `ChainEdge`; predicates `hasEdge`, `edgeFrom`, `edgeTo`, `subsumes`, `cutPoint`; `severity`/`occurrence`/`detectability` also on `Chain`; `hasEvidence`/`confidence` also on `ChainEdge`.
- **Consumers:** `core/ontology.py` (validate/Turtle/JSON-LD), the CBOM and SARIF mappings (unchanged, no Chain/ChainEdge mapping), docs/ontology/README, ADR-040 note. Nothing in the pipeline writes chain triples yet, so no data store or contract changes. Rollback: revert the commit (the lock is append-only, so the revert removes its own line).
- **Criterion mapping (phase a):** "every edge/chain is a validated triple with confidence and evidence" is enforced by the `required` rule (tests below); the schema-violating output rejection and byte-stability are exercised end to end in phases (c) and (d).

## Phase (b): Go in the code index
Changes `core/code_index.py` (language tables, `_go_receiver_type`, Go declarations, `_go_route`, `_go_group`, typed SQL sinks), `requirements.txt` (exact pin). Consumers: chat tools, validator, crypto/component map readers of `build_index` (they now see `.go` files as indexed instead of `unsupported`), container image (one abi3 wheel). Rollback: revert the commit. ADR: ADR-025 addendum.
