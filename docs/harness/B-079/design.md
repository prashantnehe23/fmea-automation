# B-079 design (phased; ADR-037 Accepted, amended 2026-12-06)

Phases: (a) vocabulary 0.6.0, (b) Go in the code index, (c) linker stage + path verifier + scoring (after B-074), (d) Turtle export, chain diagram, remediator ranking.

## Phase (a): vocabulary and schema predicates (this record)
- **Change:** `docs/ontology/fmea.vocab.json` 0.5.0 to 0.6.0; `VERSIONS.lock` line appended; `core/ontology.py::validate` gains a `required` check (a `ChainEdge` must carry `edgeFrom`, `edgeTo`, `hasEvidence`, `confidence`).
- **Vocabulary:** drop "provisional"; `trust_boundary` becomes `trust-boundary`; class `ChainEdge`; predicates `hasEdge`, `edgeFrom`, `edgeTo`, `subsumes`, `cutPoint`; `severity`/`occurrence`/`detectability` also on `Chain`; `hasEvidence`/`confidence` also on `ChainEdge`.
- **Consumers:** `core/ontology.py` (validate/Turtle/JSON-LD), the CBOM and SARIF mappings (unchanged, no Chain/ChainEdge mapping), docs/ontology/README, ADR-040 note. Nothing in the pipeline writes chain triples yet, so no data store or contract changes. Rollback: revert the commit (the lock is append-only, so the revert removes its own line).
- **Criterion mapping (phase a):** "every edge/chain is a validated triple with confidence and evidence" is enforced by the `required` rule (tests below); the schema-violating output rejection and byte-stability are exercised end to end in phases (c) and (d).

## Phase (b): Go in the code index
Changes `core/code_index.py` (language tables, `_go_receiver_type`, Go declarations, `_go_route`, `_go_group`, typed SQL sinks), `requirements.txt` (exact pin). Consumers: chat tools, validator, crypto/component map readers of `build_index` (they now see `.go` files as indexed instead of `unsupported`), container image (one abi3 wheel). Rollback: revert the commit. ADR: ADR-025 addendum.

## Phase (c): the linker stage (design, 2026-12-06; waiting for the anchor's answers marked **Q**)
Split into two PRs: **c1** `core/chain_linker.py` as a pure module (no pipeline, no I/O), its synthetic fixtures and tests; **c2** the pipeline stage, `STAGES`, partial result, estimate, result keys.

**Where tags come from (Q1, decided 2026-12-06 by the engineer as proposed; ADR-037 amended).** Findings carry no structured preconditions/effects today. One model call per chunk of at most 60 findings reads the findings (title, attack chain, evidence, exploit-path steps, all as data blocks) and returns, per finding, `preconditions` and `effects`: each `{term, file, quote}` with `term` from the controlled vocabulary. Proposal: the tags are stored with the chains (`result["chains"]["tags"]`), not on `FailureMode` (this amends ADR-037 decision 1's "extend the finding schema"). *Benefit:* no change to saboteur, registry, replay recordings or cached results; the vocabulary can be revised without touching findings. *Trade-off:* tags are not available to other stages, and they are recomputed per scan.

**Pipeline (c2).** New stage `chains` between `llm_judge` and `registry` in `STAGES` (`ScanProgress.enter`, `agent_span("chains")`, spend ceiling, cancel, partial result: a stopped scan has no `chains` and lists the stage in `stages_not_run`). Chunks run through `parallel.ordered_map`. The model call is one function per chunk, `chain_linker.tag_chunk(chunk) -> dict`, keyed by the chunk's sorted finding ids, so lane R's B-071 `resumable(stage, key, ...)` can wrap it; I will coordinate with them on whichever lands second (migration 6 is theirs, I add none).

**Flow per scan.**
1. `tag_chunk` (model). The answer must parse, every term must be in the vocabulary, every finding id must exist; otherwise the chunk is retried once with the error list (data-framed) and, if still invalid, dropped, counted in `chains_stats["rejected_output"]`, and never stored.
2. Evidence: each tag's quote is located in the file with `path_verifier.locate`; a tag whose quote is not found is discarded (`chains_stats["rejected_by_verifier"]`). Tags keep the corrected line.
3. `match_edges(tags)` (deterministic, exact term equality): A to B if an effect of A equals a precondition of B and A is not B. Cap: node degree 25 through `entity_graph.cap_edges`, chain length 4 (`chains_stats["rejected_by_caps"]`). Impossible-edge rules, all deterministic: unverified quote on either side, self-edge, an edge that closes a cycle.
4. Chains: every simple path of 2 to 4 findings in the edge graph that is not a prefix-subpath of a longer one. An edge's evidence is the effect location of A and the precondition location of B plus a confidence (min of the two tags' confidences from the model, 0 to 1).
5. Scoring (ADR-037 decision 4): Severity = max node severity; Detection = max node detection; Occurrence = max(1, round(10 × product of node occurrence/10)) (**Q2**: the product makes chains rarer than their parts by construction, so a 6 and a 6 give 4; the alternative is min, which does not shrink; I propose the ADR's product); RPN = S×O×D. `subsumes` = the chain's findings; the register's per-finding RPN is untouched.
6. Cut points: for each chain, the finding that lies on the most chains (ties: lowest finding id); the remediator ranking by chain weight is phase (d).
7. All edges, chains and cut points are written as ontology triples (`fmea:chainedge-…`, URIs from `finding_uri`) and validated by `ontology.validate` before they are stored in `result["chains"]["triples"]`. Stored in the scan result and snapshot only (ADR-037 decision 5 as amended).

**Result keys.** `result["chains"] = {"status": "ok"|"partial"|"none", "tags", "edges", "chains", "triples"}`; `result["chains_stats"] = {"considered", "matched", "rejected_by_verifier", "rejected_by_caps", "rejected_output"}`.

**Consumers affected.** `workflows/fmea_pipeline.py`, `core/partial_result.STAGES`, `core/estimate.py` (+1 call per 60 findings), the scan snapshot, the telemetry span name, the progress announcements in the front end (stage label). Not touched: registry tables, migrations, findings schema.

**Cost.** One call per ≤60 findings, plus at most one retry; input is the finding text (about 150 tokens per finding), output about 60 tokens per finding. The report states the measured calls per fixture.

**Fixtures and criteria mapping (c1).** `tests/fixtures/chains/{ci_release,web_admin,data_export}`: three small invented repositories (files plus labelled findings with ids) and a canned model answer each (the model is replaced by a fake `ask`, no network). `ci_release` is the positive control modelled on the retagged-action incident (a mutable action tag lets a build step run with a token, the artifact is swapped, then published and signed). Each fixture must reproduce its labelled findings with correct file:line evidence, compose at least one chain, and reject a planted impossible edge (a tag whose quote is not in the file, a self-edge, a cycle). A schema-violating answer (unknown term, unknown finding id, not JSON) is rejected, retried once and never stored. Byte-stable Turtle is phase (d); `triples` ordering is deterministic here.

**Rollback.** c1 is additive (new module and tests). c2: revert the commit; a stored `chains` key is ignored by older code.

## Phase (d): outputs (design, 2026-12-06)
- **Turtle:** `chain_linker.chains_turtle(chains)` over the stored triples (the serializer sorts and de-duplicates, so identical rescans give identical bytes); `GET /api/scans/{scan_id}/chains.ttl` (permission `read`, project scope `scan_id`, 404 when the scan has no chains).
- **Diagram:** `frontend/src/components/ChainDiagram.jsx`, inline SVG per chain (nodes, arrows with term and confidence, the cut point marked), a list of links with `file:line` evidence, shown in the scan result view; a notice when the chain analysis failed or was partial. No new dependency.
- **Remediator:** `apply_and_rescan(..., chains=)` applies fixes ordered by (chain weight, RPN) descending, where a finding's chain weight is the sum of the RPN of the chains through it (a finding on no chain has weight 0, so with no chains the order is by RPN as before). Each `RemediationResult` carries `chain_weight` and `chain_weight_after` (from the in-memory rescan, matched by name like the RPN). The route passes the stored chains and restores `finding_id` on the deserialised findings (the model's input coercion drops it).
- **Choice to review:** chain weight as a sum, and chain-first ordering, are mine (ADR-037 says only "ranks fixes by chain weight through each node"). Reversible: one key function.
