# B-065 — report

**Outcome:** criteria 1 and 2 done and proved by tests. Criterion 3 is open on two things only the engineer can do: review the customer statement, and decide the landing-page wording where it claims more than the code supports. No gap was fixed here; seven are proposed.

## Built
- `docs/THREAT-MODEL.md`: 16 trust boundaries, each with control citations, named tests and residual risk; a gaps table (G-1 to G-7) with a proposal for each.
- `docs/CUSTOMER-DATA-FLOW.md`: one-page statement, 12 claims each tied to a cited line and a test, a "not promised" section, and every data or security claim on the landing page with a verdict.
- `core/untrusted.py::model_data_block` and its use at every prompt site that carries earlier model output: surveyor map to saboteur, controls assessor, linkage, actuary, validator (batch and single), corrective, preventive, remediator, judge, fix proposals, path verifier, chat findings and summary, and the learning-memory lists and the locked and previously-fixed name lists in the saboteur prompt.
- Tests: `tests/test_b065_model_text_in_prompts.py` (4), `tests/test_b065_threat_model.py` (11).

## Evidence
Full suite: `1094 passed` (1079 before). The prompt test fails on the pre-change prompts (saboteur system map outside a block) and passes now. Verifier mutation checks: a wrong line number, a non-existent test name and a new unlisted landing claim each fail a test.

| Criterion | Status | Evidence |
|---|---|---|
| Each boundary names control and at least one test | done | `test_each_boundary_names_a_control_with_a_citation_or_code_path_and_at_least_one_test`, `test_every_citation_points_at_code_that_still_holds_the_quoted_text_near_the_cited_line` (every `file:line «text»` checked), `test_every_named_test_exists` |
| Finding name with instructions only inside blocks | done | `test_hostile_text_reaches_every_later_prompt_only_inside_untrusted_blocks` (12 routes, the text is proved to reach each prompt), `test_a_finding_name_cannot_close_its_block_or_open_another`, `test_every_route_by_which_a_name_reaches_the_saboteur_is_covered`, `test_a_long_finding_list_is_never_cut` |
| Statement matches the code | verified by tests for each claim; **engineer review open** | `test_every_customer_claim_has_code_evidence_and_a_test` and the tests the claims name; five statements had no test and got one (front end raw HTML, environment key on disk, telemetry columns, CBOM key bytes, outbound connections) |
| Landing page claims nothing beyond it | **open** | L2 ("handled as data... they do not succeed") and L5 ("secrets redacted before any model sees them") claim more than the code supports. `test_the_landing_page_statements_in_the_flow_document_are_on_the_page_and_nothing_else_about_data_is` stops new unlisted claims |

## Findings for the anchor (proposed items, not fixed)
G-1 scanned code is put into prompts without a data delimiter (the largest hostile input); G-2 pull-request verdict depends on model-assigned severity; G-3 keys and tokens are stored in plain text without `FMEA_SECRET_KEY` and nothing refuses that; G-4 learning memory is on by default although the code comment calls it opt-in; G-5 chat decisions text not framed; G-6 typed business context is sanitised but not redacted; G-7 `FMEA_LLM_MODE=record` has no guard and replies can quote code.
Suggested landing wording for the engineer: L5 "recognised secrets redacted before any model sees them"; L2 "Instructions hidden in your README, and text a model wrote from your code, are passed to later steps as marked data. The code itself is read as text. Our adversarial test repositories did not change the findings in the benchmark runs of November 2026" (only if the benchmark results support it).

## Unverified
- Behaviour with real models: prompts now carry framed blocks, and sanitising can change a name that contained markup. The existing benchmark and evals were measured on the old prompts; a live run (B-059) should confirm recall did not move. Not run: needs keys and budget.
- Replay recordings: none exist yet, so none are invalidated; any later recording must be made after this change.
- Whether the adversarial benchmark still holds is not tested in CI.

## Review
Self-review only (no fresh-subagent review), as for B-061, B-089 and B-080 phase 1. Security view: the change reduces what a model-written string can do to a later prompt; it adds no input path.

## Release notes
Prompt text changes in 14 places; documents added. No migration, no dependency. Rollback: revert the PR. Monitor: finding counts and recall on the next live benchmark run; names that fail to pair (fall back to position) in logs.

## Follow-up N2a (2026-12-05, engineer's decisions via the anchor)
Landing page corrected: L5 now says "recognised secrets"; L2 says README and model-derived text are passed as marked data, that code is read as text, and what the adversarial benchmark showed (backlog B-025 note: both models still found the seeded issues). `docs/CUSTOMER-DATA-FLOW.md` section 5 updated; the claims-listing test passes unchanged in logic. Criterion 3 stays open for the engineer's review of the statement and the page. Gaps became items: G-3 B-090, G-1 B-091, G-4 and G-7 B-092, G-2/G-5/G-6 B-093.
