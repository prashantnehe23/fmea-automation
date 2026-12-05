# B-087 part 1 — design (ADR-040, Accepted 2026-12-05)

Scope: vocabulary as data, validator, serializers, `finding_uri` seam. Part 2 (done): `finding_uri` on B-061 `finding_id`; registry and scan export.

## Context map
- **New:** `docs/ontology/fmea.vocab.json` (TBox, reviewed), `docs/ontology/README.md`, `core/ontology.py` (loader, validator, `finding_uri`, serializers), `tests/test_ontology.py`.
- **Read-only inputs:** `core/root_cause_domains.json` (ADR-016 domains; the ontology references it, never copies it), `core/findings.py` STATES (ADR-019), `finding_identity` (B-031).
- **Untouched:** B-061 code, API routes, registry/DB, agents.

## Decisions within ADR-040
- TBox = `fmea.vocab.json` (version, classes, predicates with domain/range, controlled vocabularies, SARIF/CBOM/OCSF mappings, ADR-037 vocabulary flagged `provisional`). ABox = triples `(subject URI, predicate, object)` supplied by callers; never stored in `docs/ontology/`.
- Root-cause domains and lifecycle states are read from `core/root_cause_domains.json` / `core.findings.STATES` at validation time, so adding a domain changes no instances.
- URIs: `fmea:<type>-<id>` in namespace `urn:fmea:` (changed from `/` during build: `/` is not valid in a Turtle prefixed local name; recorded in the ADR-040 amendment); `finding_uri(...)` is the only place a finding URI is built (now the B-061 `finding_id` via `finding_uri_token`). Unvalidated strings cannot become entities: the validator requires a URI to match its declared type.
- Serializers sort triples and escape deterministically; no dependency.

## Criteria map
| Criterion | Part | Test |
|---|---|---|
| Versioned as code, CI-gated | 1 | vocab hash pinned to version |
| Export determinism on real registry | 2 | fixture determinism (part 1); pipeline-backed registry and scan exports, two databases and a same-registry rescan (part 2) |
| Add domain, instances unchanged | 1 | fixture ABox byte-identical |
| Validator rejects type violations | 1 | negative tests |
| Report | 1 (final in 2) | — |

## Blast radius / reversibility
Additive files only; no consumer yet. Cheap to reverse.
