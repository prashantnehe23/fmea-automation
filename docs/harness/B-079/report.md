# B-079 report
## Phase (a): vocabulary 0.6.0 (ADR-037 decisions 1 and 2 amendments in the ADR)
| Criterion | Evidence |
|---|---|
| Every edge/chain is a validated triple with confidence and evidence (schema level) | `test_validator_accepts_a_chain_with_edges_scores_subsumed_nodes_and_cut_points`, `test_validator_rejects_a_chain_edge_without_evidence_or_confidence`, `test_validator_rejects_an_edge_that_is_only_referenced`, `test_validator_rejects_malformed_chain_triples` |
| Chain Turtle is byte-stable (schema level; end to end in phase d) | `test_chain_turtle_is_byte_stable_regardless_of_input_order` |
| Vocabulary final and lock updated | `test_adr037_vocabulary_is_final_with_the_hyphenated_trust_boundary_term`, `test_vocab_matches_the_latest_version_lock_entry` |

Full suite: 1356 passed. Negative control: the new tests failed (7) before the vocabulary change.
Unverified (later phases): linker, rejection/retry of schema-violating model output, fixtures, scoring, remediator ranking, evaluation. Cost: no model calls in this phase.
Rollback: revert the commit.
