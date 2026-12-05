# ADR-038: Crypto Inventory and PQC Readiness Scan Phase (crypto_scanner)

**Status:** Accepted (engineer, 2026-12-05, with the phasing below)  **Date:** 2026-12-05 (revised; supersedes the 2026-12-04 draft)  **Backlog:** B-080  **Depends on:** ADR-040

## Context

The platform has no cryptographic visibility: scans find failure modes in code and CI, but not which algorithms are used where or whether they are quantum-ready. NIST finalized FIPS 203 (ML-KEM), 204 (ML-DSA), 205 (SLH-DSA) in Aug 2024; RFC 9180 (HPKE) standardizes hybrid KEM; NIST IR 8547 and CNSA 2.0 set transition expectations. Buyers increasingly require a CBOM and a quantum-readiness posture per project and per portfolio.

## Decision

1. New `crypto_scanner` phase before `validator`, for any scanned repo: deterministic rules over the code index (primitives, RNG misuse, KDFs, TLS config, hardcoded keys) + dependency manifests checked against OSV/GHSA and `govulncheck`; LLM pass for context only, constrained to emit validated triples (ADR-040).
2. `CryptoInventory` persisted per project as ontology instances (Algorithm, CryptoAsset, CodeLocation types from `fmea:`): algorithm, purpose, file:line, stdlib/dependency, standard status. Rescan diff raises drift findings; CBOM export per scan and per release, mapped to the ontology (not a fork of the CBOM schema).
3. The standards table (FIPS 203/204/205, RFC 9180, NIST IR 8547, CNSA 2.0; statuses deprecated / legacy-classical / transitional-hybrid / PQC-native) is **ontology TBox data**, versioned with the ontology via PR (ADR-040 decision 2), not prompt text.
4. Validator emits crypto findings with migration paths (hybrid constructions during transition, re-encrypt long-lived data, PQC signatures for long-term artifacts); actuary adds a quantum-exposure factor to Severity under the ADR-020 floors.
5. Agility policy per project (`allowed_algorithms`, `require_pq_for_new_data`) enforced on every scan; remediator generates test stubs (ACVP KATs, interop, downgrade rejection, fuzz); PR check (ADR-029) fails on new deprecated primitives.

## Alternatives considered

- Rely on SAST/SARIF import of external scanners (ADR-028) only: no inventory, drift, standards mapping or org posture; rejected as the sole mechanism.
- LLM-only crypto detection: high false-positive rate without the deterministic first pass.
- Defer until after go-to-market: quantum readiness is a current procurement requirement, not a later one.
- Standards table in prompts/config: rejected; versioned ontology data is auditable and diffable.

## Consequences

- One more scan phase (cost/latency; chunk per B-028); the standards table has an owner and version bumps via the ontology process.
- Findings carry evidence and migration paths and stay defensive (ADR-024).
- CBOM export format (CycloneDX crypto fields vs CBOM spec) is a sub-decision recorded when accepted, mapped through the ontology.

## Accepted 2026-12-05: phasing and notes

**Phase 1, deterministic (no model calls, no network at scan time).**
- Rules over the code index: primitives, RNG misuse, KDFs, TLS configuration and hardcoded keys.
- Crypto-library inventory from dependency manifests.
- `CryptoInventory` as ontology instances, with file:line.
- Drift findings on rescan.
- The standards table as ontology TBox data.
- CBOM export per scan.
- A PR-check (ADR-029) failure on a new use of a deprecated primitive.

Phase 1 needs neither the spend ceiling (B-063) nor record/replay (B-073).

**Phase 2, model-assisted and enrichers.** Phase 2 starts after B-063 and B-073 are merged.
- The model context pass, constrained to validated triples.
- OSV/GHSA/`govulncheck` lookups as best-effort enrichers (ADR-040 decision 8). A slow or unreachable feed degrades the result and never blocks the scan.
- The actuary's quantum-exposure factor under the ADR-020 floors.
- The per-project agility policy.
- Remediator test stubs: KAT, interop, downgrade and fuzz.
- CBOM export per release.

**Notes:**
- The B-087 vocabulary (version 0.1.0) has no `Algorithm` or `CryptoAsset` class. B-080 adds them, together with the standards table, as a TBox data change with a version bump (ADR-040 decision 2).
- The code index (ADR-025) covers Python, Java, C# and TypeScript/JavaScript. Go code is inventoried only once B-079 adds Go to the index; until then, Go is covered through its manifests only.
