# Delivery log

State for the feature-delivery harness. The feature list is `docs/BACKLOG.md` (the go-to-market build order at its top), not a separate `FEATURES.md`; design records are ADRs in `docs/decisions/`. One line per stage transition.

| Date | Item | Stage | Outcome |
|---|---|---|---|
| 2026-11-21 | B-044 | Close | Done, PR 15 merged |
| 2026-11-21 | B-048 phase 0 | Close | Done, PR 16 merged |
| 2026-11-21 | B-042 | Select / Design | Blocked: ADR-026 needs engineer acceptance (draft written) |
| 2026-11-21 | B-015, B-043 | Select | Blocked: ADR-027 needs engineer acceptance (draft written); B-043 also needs B-015 |
| 2026-11-21 | B-031, B-040 | Select | Blocked: ADR-019 and ADR-024 are Draft and need acceptance |
| 2026-11-21 | B-028 phase 0, B-012, B-045, B-011, B-016 | Select | Blocked by dependencies (B-031, B-015, B-043) |
| 2026-11-21 | B-046, B-048 phase 1, B-049 | Select | Blocked by dependencies (B-028 phase 0, B-015, B-043) |
| 2026-11-21 | B-047 | Select | Eligible; not started (live verification needs a valid key and a local endpoint) |
| 2026-11-21 | ADR-019, 024, 026, 027 | Design | Accepted by the engineer |
| 2026-11-21 | B-042 | Plan / Build / Verify / Review | Implemented; independent review: no critical, important findings fixed; container run unverified |
| 2026-11-21 | B-042 | Close | PR opened and merged; stays in progress for the container run and licence |
| 2026-11-21 | B-015 | Plan / Build / Verify / Review | Implemented; independent review: no critical, important findings fixed |
| 2026-11-21 | B-015 | Close | PR opened and merged |
| 2026-11-21 | B-043 | Plan / Build / Verify / Review | Implemented; independent review: no critical, important findings fixed; real private repo not tested |
| 2026-11-21 | B-043 | Close | PR opened and merged |
| 2026-11-21 | B-031 | Plan / Build / Verify / Review | Implemented; independent review: no critical, important findings fixed; not measured with a real model |
| 2026-11-21 | B-031 | Close | PR opened and merged |
| 2026-11-21 | B-028 phase 0 | Plan / Build / Verify / Review | Implemented; review findings fixed; benchmark re-run (recall, precision, Quick cost) not done |
| 2026-11-21 | B-028 phase 0 | Close | PR opened and merged; item stays open for the benchmark |
| 2026-11-21 | B-012 | Plan / Build / Verify / Review | Implemented; review findings fixed; real-repository run not done |
| 2026-11-21 | B-012 | Close | PR opened and merged; item stays open for the real run |
| 2026-11-22 | B-040 | Plan / Build / Verify / Review | Implemented; review findings fixed; Large 4 block rate and recall not measured |
| 2026-11-22 | B-040 | Close | PR opened and merged; item stays open for the live measurements |
| 2026-11-22 | B-030 | Plan / Build / Verify / Review | Implemented; review findings fixed; cost before/after not measured |
| 2026-11-22 | B-030 | Close | PR opened and merged; item stays open for the cost measurement |
| 2026-11-22 | B-029 | Plan / Build / Verify / Review | Implemented; critical review finding fixed; benchmark agreement not measured |
| 2026-11-22 | B-029 | Close | PR opened and merged; item stays open for the benchmark agreement |
| 2026-11-22 | B-047 | Plan / Build / Verify / Review | Phase 1 implemented; two critical review findings fixed; live checks and Bedrock open |
| 2026-11-22 | B-047 | Close | PR opened and merged; item stays open |
| 2026-11-22 | B-045 | Plan / Build / Verify / Review | Implemented; critical review finding fixed; real tool exports and browser check open |
| 2026-11-22 | B-045 | Close | PR opened and merged |
| 2026-11-22 | B-048 phase 1 slice A | Plan / Build / Verify / Review | Findings view and JS test framework built; review findings fixed; browser look not done |
| 2026-11-22 | B-048 phase 1 slice A | Close | PR opened and merged; phase 1 stays open for slices B to D |
| 2026-12-05 | B-061 | Design / Plan / Build / Verify | ADR-041 accepted with corrections A and B; implemented test first; self-review done, independent subagent review not run |
| 2026-12-05 | B-087 part 1 | Design / Build / Verify / Review | Vocabulary, validator, serializers built test-first; review findings fixed; real-registry export open for part 2 |
| 2026-12-05 | B-087 part 2 | Build / Verify | finding_uri on B-061 ids; registry and scan export with determinism and parse tests; serializers made linear; item done |
| 2026-12-05 | B-089 | Build / Verify | Pipeline, actuary and PR check pair by finding_id; 4 new tests; self-review only |
| 2026-12-05 | B-080 phase 1 | Design / Build / Verify / Release prep | Deterministic crypto inventory, drift, CBOM (CycloneDX 1.6, schema-checked), vocabulary 0.2.0, PR gate; 1071 passed; phase 2 open; self-review only |
| 2026-12-05 | B-073 | Design / Build / Verify | Record/replay at _create, 8 tests; real pinned recording still open (needs live keys); self-review only |
| 2026-12-05 | B-065 | Design / Build / Verify / Release prep | Threat model and customer data-flow statement with checked citations; model-derived text framed as data at every prompt site; 1094 passed; criterion 3 open (engineer review, landing wording L2/L5); 7 gaps proposed; self-review only |
| 2026-12-05 | B-070 | Design / Build / Verify | Retry + timeout policy at _create, fault injection, replay-miss fails stage; 10 tests; self-review only |
| 2026-12-05 | B-063 | Design / Build / Verify | Spend ceilings on every entry point, partial results, daily ceiling, admin-only settings; self-review only |
| 2026-12-05 | B-065 follow-up N2a | Build / Verify | Landing page L2 and L5 corrected; statement table updated; criterion 3 awaits engineer review |
| 2026-12-05 | B-060 | Design | Draft ADR-042 written and sent to the anchor; no code until accepted |
| 2026-12-05 | B-090 | Design / Build / Verify / Release prep | encrypt refuses without FMEA_SECRET_KEY; routes 409; health lists plaintext keys; 1113 passed; self-review only |
| 2026-12-05 | B-091 | Design / Build / Verify / Release prep | code_block frames scanned code in nine prompt routes; content-derived id; G-1 closed; landing L2 reworded; 1118 passed; live benchmark comparison left to B-059 |
| 2026-12-05 | B-092 | Design / Build / Verify / Release prep | Learning memory on by default with per-project opt-out (stored setting wins over the request), record mode refused without FMEA_LLM_ALLOW_RECORD=1; G-4 and G-7 closed; 1151 + 109 passed; self-review only |
| 2026-12-05 | B-060 | Build / Verify | ADR-042 accepted; scan jobs, bounded queue, reserved PR slot, cancel, restart recovery, atomic end-of-scan commit; 17 tests; self-review only |
| 2026-12-05 | B-080 phase 2a | Design / Build / Verify | crypto stage, context pass, OSV enricher, manifest versions, vocabulary 0.3.0; default of OSV lookup pending engineer; 2b and 2c open |
| 2026-12-05 | B-094 | Build / Verify | Partial-scan notice, stage list, scan-list marker; 4 frontend tests; self-review only |
| 2026-12-05 | B-062 | Design / Build / Verify | PRAGMA user_version migrations, online backup, backup/restore script, runbook followed by hand; flaky concurrent-open race fixed (root cause reproduced); 8 tests; self-review only |
| 2026-12-05 | B-080 phase 2b | Design / Build / Verify | agility policy (API only), deterministic stubs, CBOM per release; criteria for stubs and release CBOM ticked; 2c next |
| 2026-12-05 | B-080 phase 2c | Design / Build / Verify | separate quantum_exposure rating (engineer option 1), register unchanged; vocabulary 0.4.0; ADR-038 dated decision; all B-080 criteria ticked |
| 2026-12-05 | B-064 | Design | ADR-027 amendment (Draft) written and sent to the anchor; no code until accepted |
| 2026-12-05 | B-088 | Design / Build / Verify | gated catalog, inventory import (CSV, JSON), resolve, degree cap 25, vocabulary 0.5.0; per-portfolio scope; migration conversion pending B-062 |
| 2026-12-05 | B-064 | Build / Verify | ADR-027 amendment accepted; project membership, central route scope check, body-scoped checks, token and stored-credential repository lists, migration 5; 49 matrix and behaviour tests; self-review only |
| 2026-12-05 | B-093 93a | Design / Build / Verify | business context redacted at WorkspaceContext construction and on chat read; chat decision titles framed as data; G-5 and G-6 closed; 93b waits for ADR-029 amendment |
| 2026-12-05 | B-093 93b | Design / Build / Verify | ADR-029 amendment accepted; deterministic floors (9/9/9/9/8) and steering tripwire in the PR check; also fixed a KeyError in the phase-1 crypto gate; G-2 closed; B-093 complete |
| 2026-12-05 | B-079 | Select | ADR-037 accepted (engineer; decision 6: synthetic fixtures now, real repositories with B-046 later); B-079 approved P1; plan sent to the anchor |
| 2026-12-06 | B-079 (a) | Build / Verify | ADR-037 amended (exact match, chains in snapshot, tree-sitter-go); vocabulary 0.6.0: ChainEdge, chain predicates, required evidence/confidence on edges, trust-boundary rename |
| 2026-12-06 | B-079 (b) | Build / Verify | Go in the code index (tree-sitter-go 0.25.0 pinned): symbols, field-based calls, net/http, gin, echo entry points, sinks; ADR-025 addendum |
| 2026-12-06 | B-074 | Build / Verify | core/parallel.py ordered_map (FMEA_BATCH_CONCURRENCY, default 3) in surveyor, saboteur, controls; 5 batches 2.00 s -> 0.40 s on a fixture; order identical to sequential |
| 2026-12-06 | B-071 | Design | ADR-043 Draft (checkpoints keyed by STAGES, per-batch units, manual resume on the same job, inputs hash) sent to the anchor; no code until accepted |
| 2026-12-06 | B-071 | Build / Verify | ADR-043 accepted; core/checkpoints.py, migration 6, POST /api/scans/{id}/resume, api/scan_body.py; all 7 criteria proven by tests/test_b071_checkpoints.py |
| 2026-12-06 | B-097 | Design | ADR-044 Draft (key-owner mode by operator env, hard platform ceilings, calibrated estimate and confirm, 70/80/90 warnings on the job events, usage meter, continuation via B-071 checkpoints cumulative against the ceiling) sent to the anchor; no code until accepted |
| 2026-12-06 | B-097 | Build / Verify | ADR-044 accepted; key-owner modes and hard ceilings, calibrated prediction and confirmation, 70/80/90 warnings, usage meter, continue a budget-stopped scan on the same job; all 8 criteria proven by tests |
| 2026-12-06 | B-079 (c1) | Design / Build / Verify | design answered (product formula, two PRs, stage named linker); core/chain_linker.py with three synthetic fixtures, planted impossible edges, schema-violation retry; tag storage (Q1) with the engineer for c2 |
| 2026-12-06 | B-079 (c2) | Build / Verify | stage "linker" in the pipeline (checkpointed per chunk, spend stop and cancel, degrade, estimate); result["chains"] and result["chains_stats"]; first run of the linker caught a decorator slip by the B-063 ceiling test |
| 2026-12-06 | B-075 | Build / Verify | PR fast path (changed files + direct dependents; surveyor, saboteur, actuary), per-project time budget (migration 8), depth line and unexamined list in the comment; 4 of 5 criteria proven, the recorded-repository one pending the paid recording |
| 2026-12-06 | B-079 (d) | Build / Verify | Turtle export route, chain diagram in the scan view, remediator orders fixes by chain weight with before/after chain weight; finding_id restored in the remediation route; chain RPN vs finding RPN numbers recorded |
| 2026-12-06 | B-079 | Close | chain Occurrence = min (ADR-037 decision 4 amended, numbers recorded); eval-suite criterion moved to B-098 phase 2; B-079 closed. B-061 follow-up: failure_from_stored restores finding_id at every stored-finding read |
| 2026-12-06 | B-098 | Design | B-098 added to the backlog (engineer-approved P1/P2; B-079's eval-suite criterion moved into it; B-075 criterion 5 target 120 s; lane R order R11-R14); ADR-045 Draft sent to the anchor, no code until accepted |
| 2026-12-06 | B-098 / B-072 | Build / Verify | phase 1: decision trace (spans, events, chain), B-072's in-run checks as warnings on the job and progress stream, trace retention; all phase 1 criteria proven by tests/test_b098_agent_trace.py |
| 2026-12-06 | B-098 | Build / Verify | phase 2: per-agent rule and judge scores persisted with model and prompt digest; fixture eval runner (replay, live under a ceiling, split rule, per-agent delta) with the B-079 synthetic and the B-026 seeded fixtures; criteria proven by tests/test_b098_agent_eval.py |
| 2026-12-06 | B-079 (e) | Build / Verify | fix order is greedy marginal (engineer decision; ADR-037 decision 5 amended): hub counted once, standalone not starved, no-chain order unchanged, each fix says what it removes; numbers on the fixtures and an added hub scenario |
| 2026-12-06 | B-068 | Design | ADR-046 Draft (outcome events at each human decision, closed signal list, per-agent attribution through the ADR-045 trace, metrics, a 'not a real finding' action proposed because acceptance cannot be computed without it) sent to the anchor; no code until accepted |
| 2026-12-06 | B-079 (e) | Build / Verify | fix order is greedy marginal (engineer decision; ADR-037 decision 5 amended): hub counted once, standalone not starved, no-chain order unchanged, each fix says what it removes; numbers on the fixtures and an added hub scenario |
| 2026-12-06 | B-095 | Build / Verify | scan job strip (queued, running stage, cancel, resume), re-attach to a running scan after reload, plain queue-full message; reload listing of queued/failed/cancelled jobs waits for an API decision; linker stage label (B-079) |
| 2026-12-06 | B-096 | Build / Verify | project members panel on the project page (list, role change, remove, add through a username search); GET /api/projects/{id}/member-candidates (owner or admin, 3 fields, min 2 chars, cap 10) |
| 2026-12-06 | B-098 | Build / Verify | phase 2: per-agent rule and judge scores persisted with model and prompt digest; fixture eval runner (replay, live under a ceiling, split rule, per-agent delta) with the B-079 synthetic and the B-026 seeded fixtures; criteria proven by tests/test_b098_agent_eval.py |
| 2026-12-06 | B-098 phase 3 / B-067 | Build / Verify | Operations page (agent performance with a drop flag, install summary, diagnostic bundle), the finding chain panel, JSON logs with one record per failed scan; B-098 criteria complete except live eval and the pinned recording |
| 2026-12-06 | B-068 | Build / Verify | outcome_events from each human decision (finding state, score, fix, chat proposal), the dismissed state (Not a real finding), project and per-agent acceptance routes, Overview panel; no backfill |
