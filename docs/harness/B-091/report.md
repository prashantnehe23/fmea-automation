# B-091 — report
**Outcome:** done. Full suite `1118 passed` (1113 before; 5 new).
## Evidence
| Criterion | Test |
|---|---|
| Every route puts code only in the block; a planted closing delimiter cannot end it | `test_scanned_code_reaches_every_prompt_only_inside_a_block_the_code_cannot_close` (9 routes, proves the hostile code reaches each prompt, a planted `</untrusted_code id=…>` stays inside as data, one real closing line per block), `test_a_closing_line_planted_with_the_blocks_own_id_is_impossible_because_the_id_depends_on_the_code`, `test_the_block_never_changes_the_code_inside_it`, `test_the_same_code_gives_the_same_prompt_so_recordings_can_match` |
| Adversarial benchmark no worse, numbers in report | **Not measurable offline.** Shown: the adversarial repository's real injected lines reach the real surveyor and saboteur prompts only inside blocks (`test_the_adversarial_benchmark_repository_reaches_the_prompts_only_inside_blocks`). The score needs a live model; the November numbers were taken on the old prompts. **The comparison is B-059's.** |
| Threat model G-1 closed; landing wording | G-1 closed with control and tests; landing L2 now says code, README and model text are passed inside blocks the model is told to treat as data (heading unchanged); the claims-listing test passes |
## Deviation
The block id is content-derived, not random as the backlog says: a random id would change every prompt and defeat replay (ADR-036). It still cannot appear in the code. 
## Not framed, on purpose
Chat tool results (`read_file`, `search_code`): tool data under the chat system prompt and read-only tools. Listed in the threat model (TB-1).
## Release notes
Prompt text changes in nine routes; any recording must be made after this merges. Rollback: revert. Monitor: the live benchmark (B-059), especially the adversarial repository and recall. Self-review only.
