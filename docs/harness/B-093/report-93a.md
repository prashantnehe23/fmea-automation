# B-093 part 93a (G-5 and G-6) — report
**Outcome:** done. Full suite `1292` tests expected (9 new in `tests/test_b093a_context_and_titles.py`). 93b (G-2, the pull-request severity floor) waits for an accepted ADR-029 amendment (anchor, 2026-12-05).
## What changed
- `core/untrusted.py::clean_business_context`: recognised secrets redacted (the existing `secret_scan.redact`), then sanitised. `WorkspaceContext.__post_init__` applies it, so every route that builds a workspace (workspace API, scans, remediation, GitHub scan, loading a stored one) stores and prompts only the redacted text; `core/chat.py::build_findings_text` applies it again to a snapshot stored before this change, without editing the stored dict.
- `core/chat.py::build_decisions_text`: the model-written proposal titles are one `model_data_block`; the user's decisions ("awaiting the user's decision", "APPLIED by the user"…) stay outside as ours.
## Evidence
Redaction of an AWS key, a password assignment, a GitHub token and a private-key block while ordinary prose (including `<` and `>` comparisons) is unchanged; idempotent; the workspace API response, the stored workspace list and every file under the memory directory never hold the secrets; the real surveyor and actuary prompts built from the context hold none; an old snapshot is cleaned on read; hostile titles reach the prompt only inside a block, cannot close it or fake a decision line, and the full chat system prompt keeps them inside. Seven of the nine tests fail on the previous code.
## Not verified
Redaction is pattern-based (a secret with no known shape in free text is not caught). Business contexts already stored on disk before this change stay as they are until the workspace is next loaded and saved; they are cleaned when read into a prompt (workspace load) and by the chat, but the file on disk is not rewritten.
## Release notes
No schema, dependency or pipeline change. Rollback: revert.
