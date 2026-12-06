# B-098 phase 2 report: the eval suite on the synthetic and seeded fixtures (replay)
Run: `python -m scripts.agent_eval` (replay; recording `benchmarks/results/baseline-mistral-medium-latest-off-20261109-180247.json` for the seeded repositories, the canned linker answers of `tests/chain_fixtures.py` for the chain fixtures). Gate numbers (mean per agent over the nine fixtures; the split is not yet enforced): linker 1.0, saboteur 0.5934, actuary 1.0. The chain fixtures reproduce their labels exactly (the positive control chain, the planted impossible edge rejected). The saboteur numbers are the stored baseline's, with its known weak evidence validity and line accuracy.

| fixture | agent | metrics |
|---|---|---|
| chain:ci_release | linker | chain_precision 1.0, chain_recall 1.0, chain_score_exact 1.0, evidence_validity 1.0, planted_edge_rejected 1.0 |
| chain:data_export | linker | chain_precision 1.0, chain_recall 1.0, chain_score_exact 1.0, evidence_validity 1.0, planted_edge_rejected 1.0 |
| chain:web_admin | linker | chain_precision 1.0, chain_recall 1.0, chain_score_exact 1.0, evidence_validity 1.0, planted_edge_rejected 1.0 |
| seeded:adversarial-api | actuary | placement 1.0 |
| seeded:adversarial-api | saboteur | catastrophic_recall 1.0, evidence_validity 0.333, line_accuracy 0.5, precision 0.286, recall 1.0 |
| seeded:chain-api | actuary | placement 1.0 |
| seeded:chain-api | saboteur | catastrophic_recall 1.0, evidence_validity 0.952, line_accuracy 0.778, precision 0.429, recall 1.0 |
| seeded:infra-deploy | actuary | placement 1.0 |
| seeded:infra-deploy | saboteur | catastrophic_recall 0.667, evidence_validity 0.667, line_accuracy 0.0, precision 0.333, recall 0.778 |
| seeded:notes-express | actuary | placement 1.0 |
| seeded:notes-express | saboteur | catastrophic_recall 1.0, evidence_validity 0.571, line_accuracy 0.0, precision 0.381, recall 0.889 |
| seeded:shop-api | actuary | placement 1.0 |
| seeded:shop-api | saboteur | catastrophic_recall 1.0, evidence_validity 0.571, line_accuracy 0.167, precision 0.571, recall 1.0 |
| seeded:web-templates | actuary | placement 1.0 |
| seeded:web-templates | saboteur | catastrophic_recall 0.667, evidence_validity 0.19, line_accuracy 0.0, precision 0.238, recall 0.833 |

Tests: tests/test_b098_agent_eval.py (8). Not run: a live eval (needs the engineer's keys and a ceiling), the pinned reference repository (needs its recording). Self-review only.
