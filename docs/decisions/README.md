# Architecture Decision Records

This directory contains Architecture Decision Records (ADRs) for the FMEA Platform.

An ADR captures a significant architectural decision: what was decided, why, what alternatives
were considered, and what consequences follow. ADRs are immutable once Accepted — if a decision
is reversed, a new ADR supersedes it rather than editing the old one.

## Status lifecycle
`Draft` → `Accepted` → `Superseded by ADR-XXXX` (if reversed)

## Index

| ID | Title | Status | Date |
|---|---|---|---|
| [ADR-001](ADR-001-persistence-layer.md) | Persistence Layer: SQLite over PostgreSQL/DuckDB/MongoDB | Accepted | 2026-05-10 |
| [ADR-002](ADR-002-workspace-hierarchy.md) | Workspace Hierarchy: Organisation → Portfolio → Project → Component | Accepted | 2026-05-24 |
| [ADR-003](ADR-003-semantic-deduplication.md) | Scenario Identity: Embedding-Based Semantic Deduplication | Accepted | 2026-05-15 |
| [ADR-004](ADR-004-incremental-scanning.md) | Scan Strategy: Interface-Aware Incremental Scanning (Option C) | Accepted | 2026-05-24 |
| [ADR-005](ADR-005-memory-architecture.md) | Memory Architecture: Four-Level Compounding Intelligence | Accepted | 2026-05-24 |
| [ADR-006](ADR-006-architecture-graph.md) | Architecture Graph: Code-Derived Dependency Graph over EA Tool Integration | Accepted | 2026-05-24 |
| [ADR-007](ADR-007-react-frontend.md) | Frontend: React + Vite over Streamlit Extension | Accepted | 2026-05-28 |
| [ADR-008](ADR-008-fastapi-layer.md) | API Layer: FastAPI over Direct Import / GraphQL / gRPC | Accepted | 2026-05-28 |
| [ADR-009](ADR-009-observability.md) | Observability: Telemetry, Latency & Quality Monitoring | Accepted | 2026-06-07 |
| [ADR-010](ADR-010-hierarchy-persistence.md) | Hierarchy Persistence: SQLite Replaces localStorage | Accepted | 2026-06-21 |
| [ADR-011](ADR-011-multi-provider-llm.md) | Multi-Provider LLM via OpenAI-Compatible Registry | Accepted | 2026-10-18 |
| [ADR-012](ADR-012-reasoning-control.md) | User-Controlled Reasoning Level with Automatic Token Scaling | Accepted | 2026-10-19 |
| [ADR-013](ADR-013-adaptive-llm-output.md) | Adaptive Handling of Verbose and Truncated Model Output | Accepted | 2026-10-19 |
| [ADR-014](ADR-014-results-chat.md) | Results Chat: Persistent Context with On-Demand Code Access | Accepted | 2026-10-19 |
| [ADR-015](ADR-015-goal-based-discovery.md) | Goal-Based Vulnerability Discovery: Inventory, Hunt, Prove, Cover | Draft | 2026-10-19 |
| [ADR-016](ADR-016-root-cause-taxonomy.md) | Root-Cause Classification: Security, Architectural, Engineering, Operational | Accepted | 2026-10-19 |
| [ADR-017](ADR-017-business-profile-system-map.md) | Business Profile and System Map; Untrusted README | Draft | 2026-10-19 |
| [ADR-018](ADR-018-corrective-preventive-remediation.md) | Remediation Split: Corrective and Preventive; No Time-Boxed Roadmap | Accepted | 2026-10-19 |
| [ADR-019](ADR-019-finding-identity-and-locks.md) | Finding Identity, Lifecycle and Lock Semantics | Accepted | 2026-10-19 |
| [ADR-020](ADR-020-severity-aware-prioritisation.md) | Severity-Aware Prioritisation and Catastrophic Guardrails | Accepted | 2026-10-24 |
| [ADR-021](ADR-021-scan-scope-and-secrets.md) | Scan Scope Transparency, Infrastructure Files and Secret Handling | Draft | 2026-10-24 |
| [ADR-022](ADR-022-agent-roster-after-goal-based-discovery.md) | Agent Roster After Goal-Based Discovery | Draft | 2026-10-24 |
| [ADR-023](ADR-023-benchmark-methodology.md) | Scan Effectiveness Benchmark Methodology | Draft | 2026-10-24 |
| [ADR-024](ADR-024-defensive-framing-and-provider-blocks.md) | Defensive-Purpose Framing Across Providers, and Handling of Provider Blocks | Accepted | 2026-11-09 |
| [ADR-025](ADR-025-code-index-build-vs-adopt.md) | Code Index: Build a Thin Tree-sitter Index, Do Not Embed Graphify or CodeGraph | Accepted | 2026-11-09 |
| [ADR-026](ADR-026-deployment-model.md) | Deployment Model: Single-Tenant Self-Hosted Container with the Customer's Own Model Key | Accepted | 2026-11-21 |
| [ADR-027](ADR-027-authentication-roles-and-repository-access.md) | Authentication, Roles, Server-Side Results and Repository Credentials | Accepted | 2026-11-21 |
| [ADR-028](ADR-028-sarif-import-export-cwe.md) | SARIF Import and Export; CWE on Every Finding | Accepted | 2026-11-22 |
| [ADR-029](ADR-029-pull-request-check.md) | Pull-Request Check Invoked from CI | Accepted | 2026-11-21 |
| [ADR-030](ADR-030-more-model-providers.md) | More Model Providers over the OpenAI Protocol (Anthropic, Azure OpenAI, Local); Bedrock Later | Accepted | 2026-11-22 |
| [ADR-031](ADR-031-frontend-test-framework.md) | Frontend Test Framework: Vitest, Testing Library, jsdom | Accepted | 2026-11-22 |
| [ADR-032](ADR-032-model-selection-and-evals.md) | Model Selection and Our Own Evals; Workflow Changes They Support | Accepted | 2026-11-22 |
| [ADR-033](ADR-033-fix-proposals-from-stored-scans.md) | Fix Proposals from Stored Scans, Targeted Context, Server-Built Diffs | Accepted | 2026-11-23 |
| [ADR-034](ADR-034-selection-and-navigation-state.md) | Where You Are: Selection, Scope and the Project Switcher | Accepted | 2026-11-23 |
| [ADR-035](ADR-035-continuous-integration.md) | Continuous Integration, Pinned Dependencies, Container Smoke Test, Dependency Audit | Accepted | 2026-11-23 |
| [ADR-036](ADR-036-model-call-record-and-replay.md) | Model-Call Record and Replay for Development and Non-Functional Tests | Accepted | 2026-12-04 |
| [ADR-037](ADR-037-exploit-chain-composition.md) | Exploit-Chain Composition Across Findings (linker agent) | Draft | 2026-12-05 |
| [ADR-038](ADR-038-crypto-inventory-pqc-scan.md) | Crypto Inventory and PQC Readiness Scan Phase (crypto_scanner) | Accepted | 2026-12-05 |
| [ADR-039](ADR-039-live-tier-runtime-correlation.md) | Live Tier: Code-Graph-Joined Runtime Correlation, Prediction and Response | Draft | 2026-12-05 |
| [ADR-040](ADR-040-fmea-ontology-as-code.md) | The FMEA Ontology as Code (shared schema, gated identity, layered sources of truth) | Accepted | 2026-12-05 |
| [ADR-041](ADR-041-stable-finding-id.md) | Stable Finding Id Across API, UI and Child Records | Accepted | 2026-12-05 |
| [ADR-042](ADR-042-scans-as-durable-jobs.md) | Scans as Durable Jobs with One Id and a Bounded Queue | Accepted | 2026-12-05 |
| [ADR-043](ADR-043-scan-stage-checkpoints-and-resume.md) | Scan Stage Checkpoints and Resume | Accepted | 2026-12-06 |
| [ADR-044](ADR-044-spend-limits-by-key-owner.md) | Spend Limits by Key Owner, Cost Prediction, Warnings and Continuing Budget-Stopped Scans | Accepted | 2026-12-06 |
| [ADR-045](ADR-045-agent-decision-trace-and-fixture-evals.md) | Agent Decision Trace, Per-Agent Performance and Fixture Evals | Accepted | 2026-12-06 |
| [ADR-046](ADR-046-outcome-signal-and-triage-acceptance.md) | Outcome Signal from Human Decisions and the Triage-Acceptance Metric | Accepted | 2026-12-06 |
