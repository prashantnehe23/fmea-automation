# Plan 2026-12-05: implementing B-079..B-088 and ADR-037..040

> Date: 2026-12-05 · Status: proposal for engineer review, nothing implemented · Inputs: repo state on main (B-058 CI merged via PR #53; B-059..B-065 P0/P1 in flight; B-070..B-078 reliability and speed items with ADR-036 accepted 2026-12-04), the 2026-11-23 system design review (gaps G1..G12), our 2026-12-04 drafts (B-079..B-086, ADR-037..039), and the 2026-12-05 ontology review.

## Principles (inherited, non-negotiable)

1. ADR first: no implementation before the engineer accepts ADR-037..040 (CLAUDE.md rule 5).
2. Defensive framing: chains, cases and playbooks are analysis artifacts with evidence; never execution instructions; humans approve every proposal and fix (ADR-014, ADR-017, ADR-024, ADR-033).
3. Evidence + confidence on every claim (ADR-040 decision 7); every finding keeps file:line evidence.
4. Every item ships with tests and a harness report in `docs/harness/B-0XX/`, and the eval suite (ADR-032) stays green.
5. CI green (B-058) and the spend ceiling (B-063) apply to every scan-touching item.

## Phases

### Phase 0 — decisions (docs only, now)
Review and accept/reject ADR-037 (revised), ADR-038 (revised), ADR-039 (revised), ADR-040 (new) and backlog items B-079..B-088. No code.

### Phase 1 — ontology foundation (B-087), after B-061 lands
B-061 (stable finding id) gives us the URI basis for findings. Deliver `docs/ontology/` vocabulary, validation tests, TBox/ABox split, triple + Turtle export of the registry. Output: deterministic, diffable exports; validation rejects invalid triples.
Depends on: B-061, B-058 (CI). Size: M.

### Phase 2 — crypto inventory and PQC (B-080)
`crypto_scanner` phase, CryptoInventory as ontology instances, standards table as TBox data, CBOM export mapped to `fmea:`, agility policy, KAT/interop/downgrade/fuzz stubs, PR gate on deprecated primitives.
Depends on: Phase 1. Size: M.

### Phase 3 — identity + chains (B-088, then B-079)
B-088: gated URIs, customer asset inventory import (2+ formats), resolver service, degree caps. B-079: linker emitting only validated triples with confidence, path/degree caps, path_verifier, cut-point ranking, Turtle export of chains, real-repo eval fixtures (B-046).
Depends on: Phase 1, B-046. Size: L (two items).

### Phase 4 — live tier, in slices (B-081 to B-086)
Order: B-081 (OCSF ingest + TelemetryEvent mapping) to B-082 (detection packs as Detection entities) to B-083 (correlation via gated URIs) to B-084 (predictor) to B-085 (response with approval gates) to B-086 (feedback: reasoning triples + outcome events + rescan-verified remediation). Each slice ships with tests and a harness report; B-083 hard-depends on B-088.
Depends on: Phases 1 and 3 (B-083), B-068 for B-086. Size: L overall, sliced.

## Dependency summary

| Item | Depends on |
|---|---|
| B-087 | B-061, B-058 |
| B-088 | B-087, B-061 |
| B-079 | B-087, B-046 |
| B-080 | B-087 |
| B-081 | B-087 |
| B-082 | B-079, B-081 |
| B-083 | B-081, B-082, B-087, B-088 |
| B-084 | B-083 |
| B-085 | B-083 |
| B-086 | B-083, B-085, B-068 |

## Parallel streams

| When | Can run in parallel |
|---|---|
| Now, before B-087 | B-046 (needed by B-079) and B-068 (needed by B-086), alongside the approved P0/P1 work |
| After B-061 | B-087 alone: every other item here depends on it |
| After B-087 | Four independent streams: B-080, B-088, B-079 (once B-046 is done), B-081 |
| After B-079 + B-081 | B-082 |
| After B-082 + B-088 | B-083 |
| After B-083 | B-085 and B-084 together; then B-086 (also needs B-068) |

After B-087 the work fits two or three people: crypto (B-080), identity then live tier (B-088, B-081 onward), and chains (B-079). Parallelism inside one scan (the new linker and `crypto_scanner` stages) comes from B-074, not from this table.

## Sequencing against current priorities

The P0/P1 foundation (B-059 proof run, B-060 jobs, B-062 migrations, B-064 project membership, B-065 threat model) stays ahead of everything here; our clusters start only after B-061 lands, and none of them blocks the pilot. B-080 is the most procurement-driven (CBOM/PQC questions already appear in the beachhead segment). The live tier (cluster C) is the largest and last, and its first slice (B-081) can start once the ontology exists, since it only needs the TelemetryEvent mapping.

## Risks and mitigations

- **Stochastic output drift:** mitigated by the ontology output contract (ADR-040 decision 8) and byte-stability tests on Turtle exports.
- **Graph pollution / dominant nodes:** mitigated by catalog gating and degree caps (B-088).
- **Cost/latency per scan:** each new phase is chunked (B-028 pattern) and covered by the spend ceiling (B-063); evals (ADR-032) measure quality per phase.
- **Identity conflicts between code graph and customer catalog:** logged and human-resolved (ADR-040 decision 5), never silently merged.
- **Scope creep into self-healing:** explicitly out of scope; ADR-024 invariant and B-085 approval gates keep humans as approvers.

## Definition of done per phase

Each phase ends with: ADR accepted (where applicable), item acceptance criteria checked in tests, harness report committed under `docs/harness/B-0XX/`, eval suite green, CI green, and a rescan of the reference fixture repo showing no regression in existing findings.
