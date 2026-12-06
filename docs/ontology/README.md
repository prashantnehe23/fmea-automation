# `fmea:` ontology (B-087, ADR-040)

`fmea.vocab.json` is the TBox: classes, predicates (domain and range), datatypes, controlled vocabularies and the SARIF/CBOM/OCSF mapping notes. Instances (ABox) are never stored here; they come from the registry and are serialized by `core/ontology.py` (triples, Turtle, JSON-LD).

- **URIs:** `fmea:<type>-<id>` in namespace `urn:fmea:`. Finding URIs come only from `finding_uri(finding_id)`, which uses the B-061 stable id (ADR-041).
- **Controlled vocabularies:** root-cause domains (`core/root_cause_domains.json`, ADR-016) and lifecycle states (`core.findings.STATES`, ADR-019) are read from their existing sources. ADR-037 preconditions/effects are final since 0.6.0 (ADR-037 Accepted); chain edges (`ChainEdge`) must carry `edgeFrom`, `edgeTo`, `hasEvidence` and `confidence` (the `required` table in the vocabulary).
- **Changing the vocabulary:** edit the JSON (or add a root-cause domain), bump `version`, and append `<version> <sha256>` to `VERSIONS.lock` (`python -c "from core import ontology as o; print(o.vocab_digest(o.load_vocab()))"`). `tests/test_ontology.py` fails if the vocabulary and the last lock line disagree. The tests run in CI and prove the version-bump discipline; that changes arrive only by pull request is a repository setting, which the tests cannot prove.

- **Crypto data (B-080, ADR-038, version 0.2.0):** classes `Algorithm` and `CryptoAsset`, and `crypto_standards` (standards, algorithms with their status and citations, known crypto libraries) live in `fmea.vocab.json`, so the version lock covers them. `core/crypto_scan.py` produces the instances; `core/cbom.py` exports them as CycloneDX 1.6.
