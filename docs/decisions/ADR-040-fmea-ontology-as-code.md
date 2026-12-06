# ADR-040: The FMEA Ontology as Code (shared schema, gated identity, layered sources of truth)

**Status:** Accepted (engineer, 2026-12-05)  **Date:** 2026-12-05  **Backlog:** B-087, B-088 (amends ADR-037, ADR-038, ADR-039)

## Context

A 2026-12-05 review of Netflix's ontology-driven observability work (their end-to-end knowledge graph) produced one lesson that applies directly to us: the hard part of joining systems is not data volume but **disagreement about what entities are**. Their systems called the same thing application, service, or cluster, and investigations spent hours reconstructing relationships a human carried in their head. Their fix was an explicit, machine-readable ontology plus a knowledge graph of typed triples, with entities gated on an authoritative catalog.

We have the same problem in miniature, and it will get worse with the live tier: the scan-time world (components, findings, chains, code locations per ADR-006/025) and the planned runtime world (telemetry events, cases, incidents per ADR-039) do not share a schema or entity identity. B-083's event-to-code join would recreate the application/service/cluster problem unless we fix identity and schema first. Two more gaps from the same review: our failure-mode classes (concepts, ADR-016) and finding instances (ADR-019) live in separate stores with no explicit split, and our graph has no hygiene caps, so one ubiquitous component could dominate every chain.

## Decision

1. **Vocabulary.** One namespace `fmea:` with types: Project, Workspace, Component, CodeLocation, TrustBoundary, DataStore, Secret, Finding, Chain, Detection, TelemetryEvent, Incident, Remediation, Evidence. Predicates use controlled vocabularies: the ADR-037 preconditions/effects ontology, the ADR-016 root-cause domains, S/O/D, and the ADR-019 lifecycle states.
2. **Ontology as code.** The vocabulary lives under `docs/ontology/`, versioned, changed only by PR, with validation constraints expressed as tests that must stay green in CI (B-058). New root-cause domains or predicates are data changes with a version bump, not code changes.
3. **Concepts vs instances (TBox/ABox).** Classes and predicates (TBox) change on a human timescale and are reviewed; instances (findings, chains, events) change per scan and are stored in the existing SQLite/JSON stores. Adding a concept never rewrites instances.
4. **Serialization.** Instances are stored as RDF-style triples in the existing stores and exported as Turtle plus JSON-LD for archival and diff-friendly debugging. A full RDF/SPARQL store is deferred until a consumer needs graph queries; the Turtle export keeps that door open without paying for it now.
5. **Layered sources of truth.** Code is ground truth for what code does (ADR-006): the code index (ADR-025) and component map are authoritative for code-level entities. The customer's asset catalog (CMDB export) is authoritative for estate-level entities (cloud resources, SaaS, IAM, non-repo services) and is imported as an enricher (B-088). The ontology is authoritative for meaning. Conflicts are logged and resolved by a human, never silently.
6. **Gated identity.** Every entity carries a type and a catalog-gated URI before it enters the graph. Finding URIs derive from the B-061 stable finding ids; code entities from the component map; estate entities from the imported catalog. Unvalidated strings (usernames, scraped dependency names) never become entities. Node degree is capped in both directions.
7. **Claims carry confidence and evidence.** Every chain edge, detection, and correlation stores a confidence value and Evidence triples (file:line, quote) alongside the claim, so consumers can weigh it.
8. **Stochastic tools constrained by the type system.** Agents (validator, linker, correlation) may reason freely but may only emit triples that validate against the ontology; invalid output is rejected and retried, never stored. Enrichers run ordered and best-effort: a slow external call degrades the graph, never blocks it.
9. **Alignment, not replacement.** Mappings to SARIF (ADR-028), CBOM (B-080), and OCSF (B-081) are documented in the ontology; we do not fork those schemas.

## Alternatives considered

- Bespoke property graph with our own query layer: rejected; not portable, and the Netflix principle is to build on open standards so future consumers are not tied to one implementation.
- Full RDF/SPARQL store now: deferred; our scale (one install, tens of repositories, per the 2026-11-23 review) does not need it, and Turtle export preserves the option.
- CMDB/EA tools as the primary source: rejected for code behavior (ADR-006, code is ground truth), accepted for estate identity (decision 5).
- Keep per-store schemas and fix joins ad hoc in B-083: rejected; that is the fuzzy-matching path that produced the application/service/cluster problem.

## Consequences

- One more reviewed artifact (the ontology) with an owner and version bumps; validation adds a bounded cost per scan (chunk per the B-028 pattern).
- Deterministic, diffable exports of findings and chains; one schema across scan, chat, PR check, and the live tier.
- Enables B-079 chains as validated triples with confidence, and makes B-083's event-to-code join deterministic instead of fuzzy.
- The ontology must stay an analysis schema: chains and cases remain artifacts with evidence, never execution instructions (ADR-024).

## Amendment made during implementation of B-087 part 1 (2026-12-05)
- **URIs:** `fmea:<type>-<id>` in namespace `urn:fmea:` (no invented domain); the type is read from the URI, and finding URIs come only from `finding_uri(...)`, which uses B-031 identity until B-061 (part 2).
- **Vocabulary files:** `docs/ontology/fmea.vocab.json` with `VERSIONS.lock` (`version sha256`, append-only); a test fails if the vocabulary, including resolved root-cause domains and lifecycle states, changes without a new lock line.
- **Serializers hand-rolled** (no RDF library); the ADR-037 preconditions/effects vocabulary was provisional until ADR-037 was accepted (final in 0.6.0). 
- **Decided 2026-12-05: `rdflib==7.6.0`, test-only (`requirements-dev.txt`, not shipped), engineer-approved.** Benefit: tests parse our Turtle and JSON-LD and check the graphs are isomorphic, which proves valid RDF rather than just deterministic text (it caught a decimal/double mismatch between the two formats). Trade-off: one more pinned dev dependency, audited by `pip-audit` in CI; nothing added to the product.

## Amendment made during implementation of B-087 part 2 (2026-12-05)
- **Finding URIs are `fmea:finding-<finding_id>`** (B-061, ADR-041, via `core.findings.finding_uri_token`). The registry and a stored scan export through `registry_triples` / `scan_triples`; chains wait for B-079.
- Registry rows carry no root-cause domain, so only scan exports include `rootCauseDomain`.

## Amendment made during implementation of B-088 (2026-12-05)
- **Catalog** (`core/catalog.py`): the only place URIs are minted: `fmea:<type>-<16 hex of sha256(source|scope|key)>`, so a URI has its class's type and no raw string becomes an entity. `gate()` accepts a triple only when its entities are in the catalog with the types the predicate expects; the rest is rejected and logged. Sources: registry, code (the component map's source files, code locations and findings by their B-061 ids) and the customer inventory.
- **Inventory import** (`core/inventory_import.py`): two generic formats (CSV; CMDB-style JSON), a class-to-type table in the vocabulary (`catalog.classes`), rejected-and-logged rows, exact repo and path linking (`implementedBy`) only. Scope: per portfolio. Decided 2026-12-05 (engineer via the anchor): import needs `ci_config`; degree cap 25.
- **Degree cap** (`core/entity_graph.py`): edges (`dependsOn`, from the code index's cross-file calls) are kept heaviest first while both ends are under the cap; the rest are dropped and logged.
- **`resolve()`** maps an event by exact inventory id, or exact file (and line), to a URI; otherwise None. Vocabulary 0.5.0.
- **Known gap:** B-080 phase 1's crypto `CodeLocation` URIs hash file and line only and are not project-scoped, while the catalog's are; they appear only in crypto triples, not in the CBOM. To be unified when B-083 joins them.
