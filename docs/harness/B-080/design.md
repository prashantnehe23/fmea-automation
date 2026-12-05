# B-080 phase 1 — design (ADR-038 Accepted 2026-12-05; ADR-040)

Status: approved by the anchor and engineer 2026-12-05 (CBOM option A, schema-checked; persistence in the snapshot; hardcoded keys via secret_scan; PR gate on diff lines). Built; see report.md. Phase 1 is deterministic: no model calls, no network at scan time.

## Context map
- **New:** `core/crypto_scan.py` (rules, manifest inventory, inventory → triples, drift, PR-gate helper), `core/cbom.py` (export), `tests/test_crypto_scan.py`, `tests/test_cbom.py`, `tests/fixtures/crypto/<repoA,repoB>/`.
- **Changed (surgical):** `docs/ontology/fmea.vocab.json` (0.1.0 → 0.2.0) + `VERSIONS.lock` line; `workflows/fmea_pipeline.py` (one call, one result key); `core/pr_check.py` (one deterministic gate); `docs/BACKLOG.md` B-080 section only.
- **Read-only inputs:** `core/code_index.py` (calls with callee + line), `core/secret_scan.py` findings (hardcoded keys), `core/ontology.py`.

## Rule set (all deterministic)
Index-first: a rule matches a `Call` from the code index (callee name, file, line). String-argument rules (`getInstance("MD5")`, `createHash('sha1')`, `new Rfc2898DeriveBytes(..., 1000)`) then read the one flagged source line; no whole-file regex scanning.
| Group | Examples | Status assigned |
|---|---|---|
| Hash | MD5, SHA-1 (hashlib, MessageDigest, createHash, MD5.Create/SHA1.Create) | deprecated |
| Symmetric | DES/3DES/RC4, AES-ECB | deprecated; AES-GCM/CBC legacy-classical OK |
| Asymmetric | RSA (new encryption → deprecated per NIST IR 8547 timeline; signatures → legacy-classical), ECDSA/ECDH/DH | legacy-classical |
| PQC | ML-KEM/ML-DSA/SLH-DSA names, HPKE hybrid | PQC-native / transitional-hybrid |
| RNG misuse | `random.random`, `Math.random`, `java.util.Random`, `System.Random` in a function whose name or callee set looks security-related (token/key/nonce/salt/iv) | finding |
| KDF | PBKDF2 with literal iteration < 600000, bare hash used as password hash, bcrypt/scrypt/argon2 = inventory | finding / inventory |
| TLS | `verify=False`, `rejectUnauthorized: false`, `CERT_NONE`, TLS < 1.2 constants, `ServerCertificateValidationCallback` returning true | finding |
| Hardcoded keys | secret_scan findings already collected for the scan, plus literal bytes/strings passed as key/IV to cipher constructors | finding |
Unknown API names are not guessed: unmatched crypto-looking calls are not inventoried.

## Data
- **Standards table + crypto-library table** live inside `fmea.vocab.json` under `crypto_standards` / `crypto_libraries` (so the existing digest and `VERSIONS.lock` test cover them): per algorithm: family, `standard_status` ∈ {deprecated, legacy-classical, transitional-hybrid, PQC-native}, `cites` ∈ {FIPS 203, FIPS 204, FIPS 205, RFC 9180, NIST IR 8547, CNSA 2.0}, quantum-vulnerable flag.
- **Vocabulary 0.2.0:** classes `Algorithm`, `CryptoAsset`; predicates `usesAlgorithm` (CryptoAsset→Algorithm), `purpose` (vocab: encryption, signature, hash, kdf, rng, tls, key-material), `source` (vocab: code, dependency), `standardStatus` (vocab), `cites` (string), `library` (string), `foundAt` domain extended to CryptoAsset. `Algorithm` URIs: `fmea:algorithm-<slug>`; `CryptoAsset` URIs: `fmea:cryptoasset-<sha256(file|algorithm|purpose|symbol)[:16]>` (line-insensitive so drift is stable). CBOM mapping entry updated from "planned" to the chosen format.
- **Persistence:** the inventory is part of the scan result (`result["crypto_inventory"]`, stored with the scan/snapshot like findings). No new table. Drift = diff against the previous snapshot's inventory for the project.

## Drift (rescan)
Keyed by CryptoAsset id. Kinds: `added`, `removed`, `algorithm_changed` (same file+symbol+purpose, different algorithm), `status_regressed` (a deprecated asset appears). Emitted as findings with file:line and standards citation. First scan has no baseline → no drift.

## Wiring (one small place per file)
- `fmea_pipeline.run_fmea`: after scope/code are known and before the validator stage, one call `crypto_scan.scan_code(code, secrets)`; result stored under one new key. The scanner splits the file-block `code` string with the existing header parser in `core/line_numbers.py`. No other pipeline edit (lane R also edits this file).
- Caveat: `code` is already redacted (ADR-021), so literal-key detection relies on secret_scan findings plus structure (a literal in key/IV position), not on key bytes.
- `pr_check._run`: before the model run, a deterministic gate scans changed files and fails the check on a deprecated primitive on a line in the diff (uses existing `_in_diff`); it runs even if the budget is reached.

## CBOM format (needs anchor decision — see message)
Recommendation: **CycloneDX 1.6 JSON with `cryptographic-asset` components (the CBOM profile, standardized as ECMA-424)**, hand-emitted, no dependency; each component carries `occurrences` (file:line) and `properties` with the `fmea:` URI; JSON-LD/Turtle of the same instances already exists via B-087.

## Criteria map (phase 1)
| Criterion | Test |
|---|---|
| Inventory correct on ≥2 fixture repos, file:line | `test_crypto_scan.py::test_inventory_*` (Python+Java fixture repo, TS+C# fixture repo; exact expected (file,line,algorithm) sets) |
| Rescan after algorithm change raises drift | `test_drift_*` (AES-GCM→ECB change, MD5 added, asset removed, first scan none) |
| Standards table versioned ontology data, cited | `test_ontology.py` lock test still passes at 0.2.0; `test_standards_*` every finding cites a known standard id; digest changes with table |
| CBOM per scan, mapped to fmea: | `test_cbom.py` (structure, deterministic bytes, `fmea:` ids, every occurrence has file:line) |
| PR check fails on new deprecated primitive | `test_pr_check_crypto_*` (MD5 in diff → fail; MD5 untouched by diff → pass; works at budget reached) |
| Report | `docs/harness/B-080/report.md` |
**Open after phase 1 (stay unticked):** remediator stubs; CBOM per release. No-model/no-network proof: test runs scanner with `socket` and `core.llm` patched to raise.

## Reversibility / blast radius
Additive except the vocab bump and two small hooks; the pipeline hook and PR gate are single calls and can be reverted independently. Vocabulary bump is the only hard-to-reverse part (instances reference it), hence the review.

## Dependencies
None proposed (tree-sitter already present; manifests parsed with stdlib `tomllib`, `json`, `xml.etree` hardened by rejecting DTDs, regex for gradle/requirements/go.mod). Trade-off: no `packaging`/lockfile resolution, so transitive crypto libraries are not inventoried in phase 1.
