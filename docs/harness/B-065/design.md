# B-065 — design

## Scope (approved: BACKLOG B-065; anchor go 2026-12-05)
Three deliverables: `docs/THREAT-MODEL.md` (boundaries, controls, tests, gaps), `docs/CUSTOMER-DATA-FLOW.md` (one-page statement with evidence), and one code change: model-derived text reaches later prompts only inside untrusted-data blocks. Security gaps found are proposed, not fixed (anchor's rule).

## Context map
- **Code changed:** `core/untrusted.py` (new `model_data_block`), the prompt builders of `agents/{saboteur,controls_assessor,scenario_linkage,actuary,validator,corrective_agent,preventive_agent,remediator,llm_judge,path_verifier}.py`, `core/fix_proposal.py`, `core/chat.py`, `memory/workspace_store.py` (learning context).
- **Not changed:** `agents/root_cause_agent.py` (already framed), code placement in prompts (G-1, proposed), landing page (engineer's copy).
- **Consumers affected:** every prompt text. Replay recordings (ADR-036) key on the prompt, so none can exist yet: only `benchmarks/recordings/PINNED.json` is in the repository, which makes this the cheap moment to change prompts. Benchmark and eval results measured before this change were taken with the old prompts.

## Decisions
- One helper for all sites rather than per-agent wrapping: 14 call sites, one rule, one place to test. It never truncates (a cut finding list would break pairing of findings and answers); `as_data_block`'s default 1,500-character cap would.
- Verifiability: the documents carry machine-checked citations (`file:line «text»`) and test names, so they cannot silently drift from the code.
- Landing page not edited: the engineer owns the wording. The statement lists each claim with a verdict and a test fails if a new data claim appears on the page unlisted.

## Criteria map
| Criterion | Where | Test |
|---|---|---|
| Each boundary names control + test | THREAT-MODEL.md §2 | `test_b065_threat_model.py` (citations, named tests, row completeness) |
| Name with instructions only in blocks | the helper and its 14 sites | `test_b065_model_text_in_prompts.py` |
| Statement matches code; landing claims nothing beyond | CUSTOMER-DATA-FLOW.md | cites + tests verified; landing: engineer decision (L2, L5) |

## Reversibility
Cheap: prompt text and documents. Risk: sanitising changes a name that contains markup or runs of spaces; the pairing falls back to position (existing behaviour).
