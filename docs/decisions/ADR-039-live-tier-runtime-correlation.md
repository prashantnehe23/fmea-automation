# ADR-039: Live Tier: Code-Graph-Joined Runtime Correlation, Prediction and Response

**Status:** Draft (for the engineer's approval)  **Date:** 2026-12-05 (revised; supersedes the 2026-12-04 draft)  **Backlog:** B-081..B-086  **Depends on:** ADR-040, B-087, B-088

## Context

The product is scan-time only. Customer estates are monitored today by SIEM/XDR/SOAR tools whose rules are generic and not tied to code-derived attack paths. OCSF is the emerging vendor-neutral telemetry schema; Sigma is the standard detection-rule format. A 2026-12-05 review of Netflix's ontology-driven observability work adds the key constraint: without a shared ontology and gated entity identity, the event-to-code join is fuzzy (their application/service/cluster problem). So the live tier is built on top of ADR-040, not beside it.

## Decision

1. Telemetry plane: ingest via existing sensors' APIs/exports (no custom agents); normalize to OCSF in the pipeline, then map to `fmea:TelemetryEvent` triples (ADR-040); retention and PII redaction per ADR-026/027 governance.
2. Detection packs emitted per scan, for any repo, as `fmea:Detection` entities: Sigma rules + SIEM query templates parameterized by that repo's own identifiers, plus watchlists (upstream action tags, OSV in dependencies, CBOM algorithms, release/attestation events, transparency-log monitors). Dual execution: export to the customer's SIEM, or evaluate on the ingested stream.
3. Correlation engine joins events to code locations **via catalog-gated URIs** (B-088), not fuzzy name matching; classifies known failure mode vs anomaly against chain preconditions (ADR-037); cases carry why (broken check, quote, file:line) and impact (blast radius, tier, ADR-017/020 floors), plus a confidence value.
4. Predictor: statistical baselines + ATT&CK mapping + intel feeds (KEV/OSV) recalibrate Occurrence with audit trail, emitted as triples; heavy ML deferred.
5. Response: playbooks per finding class; tickets; containment via SCM/cloud IAM/EDR APIs with human approval gates and full audit trail. Chains and cases remain analysis artifacts, never execution instructions (ADR-024).
6. Feedback: incident records are stored as `fmea:Incident` triples including the **human reasoning** (why this fix was chosen, hypotheses tried and ruled out), linked to finding/chain ids and to outcome events (B-068); remediation is verified by rescan; unmapped incidents become discovery hunt goals and eval cases (ADR-032).

## Alternatives considered

- Build our own sensors/agents: rejected; partner with EDR/SIEM via APIs and OCSF.
- SIEM-export-only (no own correlation): a valid v1, but loses the explainability wedge; keep as a mode.
- Full XDR/SOAR replacement: out of scope; position as the risk layer above existing scanners and SIEM.
- Fuzzy name matching for the event-to-code join: rejected; that is the failure mode ADR-040/B-088 exist to prevent.

## Consequences

- New infrastructure (pipeline, storage, residency) and customer permissions for log access and containment APIs; cost and latency budgets need ADR-032-style evals too.
- Data governance (retention, PII, residency) designed in from day one, not retrofitted.
- The ontology and identity layer (B-087/B-088) are prerequisites, which sequences the live tier after them.
