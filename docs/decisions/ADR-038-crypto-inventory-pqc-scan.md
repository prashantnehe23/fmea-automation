# ADR-038: Crypto Inventory and PQC Readiness Scan Phase (crypto_scanner)

**Status:** Accepted (engineer, 2026-12-05, with the phasing below)  **Date:** 2026-12-05 (revised; supersedes the 2026-12-04 draft)  **Backlog:** B-080  **Depends on:** ADR-040

## Context

The platform has no cryptographic visibility: scans find failure modes in code and CI, but not which algorithms are used where or whether they are quantum-ready. NIST finalized FIPS 203 (ML-KEM), 204 (ML-DSA), 205 (SLH-DSA) in Aug 2024; RFC 9180 (HPKE) standardizes hybrid KEM; NIST IR 8547 and CNSA 2.0 set transition expectations. Buyers increasingly require a CBOM and a quantum-readiness posture per project and per portfolio.

## Decision

1. New `crypto_scanner` phase before `validator`, for any scanned repo: deterministic rules over the code index (primitives, RNG misuse, KDFs, TLS config, hardcoded keys) + dependency manifests checked against OSV/GHSA and `govulncheck`; LLM pass for context only, constrained to emit validated triples (ADR-040).
2. `CryptoInventory` persisted per project as ontology instances (Algorithm, CryptoAsset, CodeLocation types from `fmea:`): algorithm, purpose, file:line, stdlib/dependency, standard status. Rescan diff raises drift findings; CBOM export per scan and per release, mapped to the ontology (not a fork of the CBOM schema).
3. The standards table (FIPS 203/204/205, RFC 9180, NIST IR 8547, CNSA 2.0; statuses deprecated / legacy-classical / transitional-hybrid / PQC-native) is **ontology TBox data**, versioned with the ontology via PR (ADR-040 decision 2), not prompt text.
4. Validator emits crypto findings with migration paths (hybrid constructions during transition, re-encrypt long-lived data, PQC signatures for long-term artifacts); ~~actuary adds a quantum-exposure factor to Severity under the ADR-020 floors~~ *(superseded 2026-12-05: see the decision at the end of this file)*.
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
- ~~The actuary's quantum-exposure factor under the ADR-020 floors.~~ *(superseded 2026-12-05: a separate rating, see the end of this file)*
- The per-project agility policy.
- Remediator test stubs: KAT, interop, downgrade and fuzz.
- CBOM export per release.

**Notes:**
- The B-087 vocabulary (version 0.1.0) has no `Algorithm` or `CryptoAsset` class. B-080 adds them, together with the standards table, as a TBox data change with a version bump (ADR-040 decision 2).
- The code index (ADR-025) covers Python, Java, C# and TypeScript/JavaScript. Go code is inventoried only once B-079 adds Go to the index; until then, Go is covered through its manifests only.

## Accepted 2026-12-05: CBOM export format and phase 1 persistence (engineer)

- **CBOM format: CycloneDX 1.6 JSON with `cryptographic-asset` components** (the CBOM profile, ECMA-424), written by hand in `core/cbom.py`. One component per algorithm with an occurrence (file, line) for every use, one `library` component per crypto dependency, and `bom-ref` set to the `fmea:` URI, so the export maps back to the ontology (`mappings.cbom` in the vocabulary). The official CycloneDX 1.6 schema and the two schemas it references (SPDX licences, JSF signatures) are vendored in `tests/fixtures/cyclonedx/` and every export is validated against them in tests with the existing `jsonschema` dev dependency. No runtime dependency. Rejected: `fmea:` JSON-LD alone (no tool reads it as a CBOM); IBM's original CBOM schema extension (superseded by CycloneDX 1.6).
- **Persistence (phase 1):** the inventory is part of the scan result and therefore of the stored snapshot (`result["crypto_inventory"]`); there is no new table. Drift compares with the previous snapshot of the project. A per-asset query across scans is deferred; if it is ever needed it comes with a B-062 migration.
- **Hardcoded keys:** the pipeline's code is already redacted (ADR-021), so detection uses the secret scanner's findings plus a literal in the key or IV argument of a cipher constructor. Key bytes never enter an inventory, a finding or a CBOM.
- **PR gate:** only a deprecated primitive on a line inside the pull request's diff (with the check's existing three-line margin) fails the check; existing uses do not. It does not depend on the model budget.
- **Vocabulary 0.2.0:** classes `Algorithm` and `CryptoAsset`; the standards table and the crypto-library table are inside `fmea.vocab.json`, so the existing digest and `VERSIONS.lock` test cover them.
- **Two additions to the accepted lists (engineer-confirmed 2026-12-05):** a fifth standard status `approved-classical` (AES, SHA-2/3, KDFs: not quantum-broken and not deprecated; without it they would be mislabelled `legacy-classical`), and `NIST SP 800-131A` in the standards table, to cite the MD5/SHA-1/DES/3DES/RC4 deprecations, which none of the six listed standards covers.

## Phase 2a built 2026-12-05 (engineer and anchor decisions)
- The `crypto` stage runs after `root_cause` inside `progress.enter` and `agent_span`; the deterministic inventory stays at result assembly. The stage adds only `context` (the model pass) and `enrichment` (OSV) to `crypto_inventory`.
- Context pass: at most 40 flagged assets, excerpts in `code_block`, answers as triples checked against the ontology and against the assets the scan produced; vocabulary 0.3.0 (`dataLifetime`, `exposure`, `securityRelevant`).
- Enricher: OSV only (`api.osv.dev`, which aggregates GHSA and the Go vulnerability database); `govulncheck` is not used (it needs a Go toolchain and another host, and adds call-graph reachability, a separate item). One attempt, 5 s, degrade-not-block, `FMEA_OSV_LOOKUP=0` switches it off; the default is the single constant `core/osv.py::OSV_LOOKUP_DEFAULT`. **Decided 2026-12-05 (engineer): lookups are on by default**, disclosed in the customer statement (host, exactly what is sent, how to switch off).

## Phase 2b built 2026-12-05
- **Agility policy** per project, API only (no form yet): `projects.crypto_policy` JSON `{allowed_algorithms, require_pq_for_new_data}` validated against the algorithm table; each scan adds `policy-violation` findings (an algorithm outside the list; a new quantum-vulnerable encryption or key-exchange use when post-quantum is required). Changing it uses the existing project PATCH, but **decided 2026-12-05 (engineer): a body that includes `crypto_policy` needs the `ci_config` permission (security engineer, administrator)**; other project fields keep their permission, and a risk manager or developer gets a plain 403.
- **Remediator stubs** are deterministic templates, not model output (a model would invent test vectors): KAT, interop, downgrade-rejection and fuzz stubs in the language of the file, each failing until filled in.
- **CBOM per release** is a named, immutable freeze of the latest stored inventory in `cbom_releases` (`POST/GET /api/projects/{id}/cbom-releases`, creation needs `ci_config`), CycloneDX 1.6 with OSV advisories in `vulnerabilities` and the model's context in occurrence notes.

## Decided 2026-12-05: quantum exposure as a separate rating; register severity unchanged; revisit after pilots
The engineer chose option 1 for the quantum-exposure item. Each use of a quantum-vulnerable public-key algorithm gets a `low` / `medium` / `high` rating (`core/crypto_exposure.py`) from the harvest-now-decrypt-later rule: confidentiality uses start at medium, long-lived data and internet exposure raise it, short-lived data and offline places lower it, a use judged not security relevant is low; a signature starts low and matters only for long-lived artefacts. It carries its reasons, its basis (purpose only, or with the model's context) and a migration path, and appears in `crypto_inventory.quantum_exposure`, `GET /api/projects/{id}/crypto/exposure`, the CBOM (occurrence notes) and the ontology (`quantumExposure`, vocabulary 0.4.0). **No FMEA register severity, occurrence, detection or priority is read or changed** (the actuary and `core/priority.py` do not mention it; a test proves a pipeline run's scores are exactly what the actuary produced). Alternative not taken: crypto findings as scored register entries (new finding source, identity, lifecycle and lock rules). Revisit after pilots.
