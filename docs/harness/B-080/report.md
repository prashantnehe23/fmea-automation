# B-080 phase 1 — report

**Outcome:** phase 1 done. Phase 2 (remediator stubs, CBOM per release, model context pass, OSV/GHSA/govulncheck enrichers, quantum-exposure factor, agility policy) stays open and starts after B-063 and B-073.

## Built
- `core/crypto_scan.py`: deterministic rules over the code index (hashes, symmetric ciphers and modes, RSA/ECC/DH, PQC names, KDFs and PBKDF2 iterations, RNG misuse in security contexts, TLS misconfiguration, key literals in cipher constructors), manifest inventory, inventory as `fmea:` triples, drift, and the pipeline entry `scan_for_pipeline`.
- `core/cbom.py`: CycloneDX 1.6 CBOM export. `tests/fixtures/cyclonedx/`: vendored official CycloneDX 1.6 schema, SPDX and JSF schemas (Apache-2.0).
- Vocabulary 0.2.0 (`Algorithm`, `CryptoAsset`, standards and library tables) with the `VERSIONS.lock` line.
- Two single-place hooks: `workflows/fmea_pipeline.py` (one import, one result key) and `core/pr_check.py` (`_crypto_gate`, a `_row` branch, one line merged into `out["new"]`).
- ADR-038 sub-decision section; `docs/ontology/README.md` note.
- No new runtime or dev dependency (`referencing` arrives with `jsonschema`, test-only).

## Evidence
Full suite: `1071 passed` (34 new tests: 23 in `test_crypto_scan.py`, 6 in `test_cbom.py`, 5 in `test_pr_check.py`). Mutation checks: PBKDF2 threshold set to 1 and the drift function emptied each fail tests.

| Criterion (phase 1) | Status | Evidence |
|---|---|---|
| Inventory correct on two fixture repos with file:line | done | exact (file, line, algorithm, purpose) sets for Python+Java (`repo_a`) and TS+C#+go.mod/package.json/csproj (`repo_b`) |
| Rescan after algorithm change raises drift | done | AES-ECB→GCM test; added/removed/deprecated-appeared; no drift for shifted lines or a first scan; real `run_fmea` run with a stored snapshot |
| Standards table versioned ontology data, cited by findings | done | table inside `fmea.vocab.json` under the digest and lock test; every deprecated-primitive finding carries citations known to the table |
| CBOM per scan, mapped to `fmea:` | done | validates against the vendored CycloneDX 1.6 schema (a mutated export fails: the check has teeth); `bom-ref` = `fmea:` URI; every use has file and line; byte-deterministic |
| PR check fails on a new deprecated primitive | done | MD5 on a diff line fails with file:line and citation; untouched existing use passes; no diff passes silently; fails when the model budget is reached; approved primitive passes |
| No model call, no network at scan time | done | AST import check of both modules; scan runs with `socket` disabled |
| CBOM per release, remediator stubs | **open (phase 2)** | — |

## Review
Security self-review of the diff: untrusted repo text only reaches regexes (linear patterns, no nested quantifiers), `tomllib`/`json`, and `ElementTree` after rejecting any DOCTYPE/ENTITY (no entity expansion); key bytes are never captured into results (test); PR-comment text goes through the existing `_md` sanitizer. **No independent fresh-subagent review was run** (same position as B-061 and B-089): the anchor's review is the second pair of eyes.

## Deviations and open points for the engineer
- Added status `approved-classical` and standard `NIST SP 800-131A` (ADR-038 sub-decision section explains; without them AES/SHA-2 would be labelled `legacy-classical` and MD5/SHA-1/DES deprecations would cite nothing).
- Detection limits: a line must contain a call the code index sees, and the algorithm name must be on that line (a cipher mode set on another line is not seen). No transitive or lockfile dependency resolution. Go source is not inventoried (manifests only, until B-079 adds Go to the index). Generic `EC` curves and bare `DH` are not matched.
- The PR gate scans the files the check fetched and uses the check's existing three-line diff margin, so a deprecated call within three lines of a changed line counts.
- A cross-scan per-asset query is deferred (B-062 migration if ever needed).
- Phase 1 findings live in `result["crypto_inventory"]`, not in the FMEA failure list (the validator/actuary integration is phase 2).

## Release notes
Additive. Vocabulary 0.1.0 → 0.2.0 (no instances stored, so no migration). New result key `crypto_inventory` in scan results and snapshots. Rollout: merge; scans after that carry the inventory; the PR gate applies to every project with PR checks enabled (a project that does not want it has no switch yet: say so if one is needed). Rollback: revert the PR; stored snapshots keep an unread key. Monitor: PR-check failures citing `crypto-deprecated-primitive`, and "crypto scan failed" warnings in logs.
