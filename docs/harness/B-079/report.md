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

## Phase (b): Go in the code index
| Criterion | Evidence |
|---|---|
| Go in the index, grammar exact-pinned | `requirements.txt` `tree-sitter-go==0.25.0`; `test_symbols_carry_the_receiver_type_and_the_line` |
| Calls resolve through fields, packages external | `test_calls_resolve_through_struct_fields_and_receivers` |
| net/http, gin, echo entry points (+ group prefixes, main) | `test_net_http_entry_points_and_main`, `test_gin_groups_are_joined_into_the_route`, `test_echo_groups_are_joined_into_the_route` |
| Sinks (gin `c.Query` and `URL.Query()` are not SQL sinks) | `test_sinks` |
| Broken Go does not raise | `test_broken_go_does_not_raise_and_other_languages_are_unaffected` |
Full suite 1413 passed (8 new; all 8 failed before). pip-audit on requirements.txt: no known vulnerabilities; abi3 wheels exist for manylinux and macOS arm64. Container image: **not built locally (no Docker daemon in this session); the CI "Container image builds and passes the smoke test" check covers it.** Known limits: see ADR-025 addendum.

## Rider (tagged B-080): tests never reach the network
`tests/conftest.py` autouse fixture `_no_outbound_urlopen` refuses `urllib.request.urlopen` to any host but loopback unless a test patches it. Check: with the guard raising a non-catchable `BaseException`, the full suite (1413) passes except its own three guard tests, so no test makes an outbound call (two did: the OSV network-closed test now simulates the closed network at `urlopen`, and the register-severity scan test turns the lookup off since scoring is its subject). Tests: `tests/test_b080_no_network.py`.
