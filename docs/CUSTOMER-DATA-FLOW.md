# Where does your code go? Data flow and security statement (B-065)

Status: draft 2026-12-05 for engineer review. Every statement below is tied to code and to a test; `tests/test_b065_threat_model.py` fails if a citation stops matching. Where the product does less than a reader might assume, it says so under "What is not promised". The full analysis is in `docs/THREAT-MODEL.md`.

## 1. In one paragraph

Faultmap runs where you run it (your server or your container). It fetches your repository from GitHub with a token you provide, sends redacted portions of it to the language-model provider you choose, under your own key, and stores the findings, and for a limited time a redacted copy of the examined source, in a database on your server. Nothing is sent to us, and the product has no telemetry that leaves your server.

## 2. The flow

1. **Fetch.** The server reads your repository from `api.github.com` (and `raw.githubusercontent.com` for public files). Your GitHub token, if you give one, is only ever sent to `api.github.com`.
2. **Scope and redact.** Files are classified; binaries, vendored and over-size files are listed as not examined. Recognised secrets are replaced by placeholders in the files that will be examined and in the README. Nothing is sent before this step.
3. **Model calls.** The redacted text, plus findings produced by earlier steps, goes to the provider and model you configured. Prompts carry a statement that the review is defensive. Text taken from your README, and text a model derived from your code, is passed as marked data.
4. **Store.** Findings, scores, your decisions and the audit trail are written to SQLite and JSON files in your data directory. The redacted examined source is kept so the results chat can show code, for a retention period you set.
5. **Use.** People sign in (password or your identity provider); CI calls the pull-request check with a token that can do nothing else.

## 3. What each claim rests on

| # | Statement | Evidence in code | Test |
|---|---|---|---|
| C1 | The product runs in your environment; it opens connections only to: the model provider you configure, GitHub (`api.github.com`, `raw.githubusercontent.com`), your identity provider if you configure one, and one public price list on `raw.githubusercontent.com` (no data about you is sent in it) | `core/llm.py:174 «openai.OpenAI(api_key=api_key, base_url=endpoint)»`, `core/oidc.py:51 «r = httpx.get(url, timeout=10)»`, `core/costs.py:67 «with urllib.request.urlopen(_LITELLM_URL, timeout=5) as resp:»` | `tests/test_b065_threat_model.py::test_the_only_outbound_connections_are_the_ones_the_statement_lists` |
| C2 | Recognised secrets (environment-file values, credential patterns, private keys) are redacted before any text is built into a prompt, including in the README | `core/scan_scope.py:270 «safe[p], found = redact(p, contents[p])»`, `core/scan_scope.py:275 «readme_text = redact(readme, contents[readme])[0]»` | `tests/test_secret_scan.py::test_agent_prompts_built_from_a_scan_contain_no_secret_value`, `tests/test_secret_scan.py::test_scan_input_contains_no_secret_value_but_keeps_the_names` |
| C3 | Which files were and were not examined, and why, is listed for every scan | `core/scan_scope.py:19 «MAX_BYTES = 300_000»` (the size budget) | `tests/test_scan_scope.py::test_manifest_lists_every_path_exactly_once_with_a_reason`, `tests/test_scan_scope.py::test_every_exclusion_has_a_stated_reason` |
| C4 | Your provider keys are yours: a key comes from your environment or your Settings. It is only ever stored encrypted: without `FMEA_SECRET_KEY` the product refuses to save one. It is never returned by the API, and a key given as an environment variable is never written to disk | `core/secrets.py:52 «raise SecretKeyMissing()»`, `core/providers.py:206 «return stored or os.environ.get(get_provider(provider_id)["env_var"]) or None»` | `tests/test_deployment.py::test_key_is_not_readable_on_disk_but_round_trips`, `tests/test_deployment.py::test_api_never_returns_the_stored_key`, `tests/test_b065_threat_model.py::test_an_environment_key_is_never_written_to_disk`, `tests/test_b090_no_plaintext_keys.py::test_without_a_secret_key_a_provider_key_is_refused_and_nothing_is_written` |
| C5 | Your GitHub tokens are only ever stored encrypted (saving is refused without `FMEA_SECRET_KEY`), are never forwarded to another host, and never appear in prompts, logs, telemetry or responses | `core/repo_credentials.py:44 «store[key] = encrypt(token.strip())»`, `core/github_fetcher.py:160 «token = token_for(owner) if url.startswith("https://api.github.com/")»` | `tests/test_repo_access.py::test_credential_never_appears_in_prompts_logs_telemetry_or_responses`, `tests/test_repo_access.py::test_token_is_not_forwarded_to_another_host_on_redirect`, `tests/test_b090_no_plaintext_keys.py::test_without_a_secret_key_a_repository_token_is_refused_and_nothing_is_written` |
| C6 | The examined source is stored in redacted form, for 30 days by default; you can set another period, or 0 to store none, and delete a project's stored source on request | `core/retention.py:19 «DEFAULT_DAYS = 30»` | `tests/test_deployment.py::test_purge_deletes_only_sources_older_than_retention`, `tests/test_deployment.py::test_zero_retention_stores_no_source`, `tests/test_deployment.py::test_delete_sources_on_request_for_one_project`, `tests/test_secret_scan.py::test_text_stored_for_the_chat_is_the_redacted_text` |
| C7 | Usage records (timings, token counts, cost, error text) are kept; prompts and model replies are not | `memory/db.py:796 «INSERT INTO telemetry»` | `tests/test_b065_threat_model.py::test_telemetry_stores_no_prompt_or_reply` |
| C8 | Everything except the health check and sign-in requires a session; roles limit what a person can change; a CI token can run the pull-request check and nothing else | `api/policy.py:116 «This route has no access policy»`, `api/policy.py:125 «A token may only run the pull-request check»` | `tests/test_auth.py::test_every_route_but_health_and_sign_in_returns_401_without_a_session`, `tests/test_auth.py::test_denied_roles_get_403_on_every_route_they_may_not_use`, `tests/test_pr_check.py::test_a_token_authenticates_the_check_and_nothing_else` |
| C9 | Instructions hidden in your code or README, or written by a model from your code, are passed to model calls inside marked blocks, with the model told to treat them as data | `core/untrusted.py:59 «def model_data_block»`, `core/untrusted.py:42 «def as_data_block»`, `core/untrusted.py:68 «def code_block»` | `tests/test_b091_code_in_blocks.py::test_scanned_code_reaches_every_prompt_only_inside_a_block_the_code_cannot_close`, `tests/test_b065_model_text_in_prompts.py::test_hostile_text_reaches_every_later_prompt_only_inside_untrusted_blocks`, `tests/test_untrusted.py::test_ac2_surveyor_prompt_carries_readme_only_as_a_data_block` |
| C10 | The model can propose a change to a score or a fix; nothing changes until a person approves it, and lowering a catastrophic severity needs a written reason that is flagged in the audit trail | `core/chat.py:457 «def _tool_propose_score_adjustment»` | `tests/test_chat.py::test_ac10_model_can_only_propose_nothing_changes_before_a_click`, `tests/test_expert_guard.py::test_lowering_below_9_with_a_justification_is_saved_and_flagged` |
| C11 | The pull-request check does not change the project's record, and its model spend is capped per check | `core/pr_check.py:200 «with budget.spend_limit(limit)»` | `tests/test_pr_check.py::test_a_check_leaves_the_registry_history_and_scan_record_untouched`, `tests/test_pr_check.py::test_the_spend_limit_stops_the_next_call_and_the_overshoot_is_at_most_one_call` |
| C12 | Crypto inventories and CBOM exports name algorithms and places, never key material | `core/crypto_scan.py:123 «def _arg_is_literal»` | `tests/test_b065_threat_model.py::test_the_cbom_and_the_inventory_carry_no_key_bytes` |

## 4. What is not promised

- **Redaction is pattern-based.** A secret that matches no known shape is sent. Business context typed into the product is sanitised, not redacted.
- **Hostile code can still try to steer the model.** Code is sent inside a marked block that it cannot close, and the model is told to treat it as data, but that is an instruction to a model, not a guarantee. The product reports what it did not examine and does not claim code is safe.
- **Keys saved by an older version may still be in plain text** until a secret key is set; `/api/health` lists them (`plaintext_keys`) and says what to do. New keys are refused without a secret key (B-090).
- **What the provider keeps is between you and the provider.** The product does not control the provider's retention or training terms.
- **Per-project learning memory is on by default.** It keeps finding names and attack-chain text per project in a JSON file on your server (G-4).
- **Access is by role, not by project.** Any signed-in user with the role can see every project (B-064).
- **Files on disk are not encrypted by the product.** Use disk or volume encryption.

## 5. Claims on the landing page

Every statement on the page about where code runs, redaction, encryption or untrusted input is listed here with how far the code supports it. The test fails if the page gains a statement of this kind that is not listed.

| # | Landing page text | Supported by | Verdict |
|---|---|---|---|
| L1 | Runs where you run it and calls the model provider you choose, including a European one. Recognised secrets are redacted before any text is sent. | C1, C2, C4 | Supported, with the pattern-based limit of section 4 |
| L2 | Your code, your README and any text a model wrote from them are passed to later steps inside marked blocks that the model is told to treat as data. Our adversarial test repository, written to make the scanner report nothing, did not suppress its findings in our November 2026 benchmark runs. | C9; the benchmark results for the adversarial repository (`benchmarks/results/`, live runs, not CI) | Supported as worded (B-091, 2026-12-05): code, README and model-derived text are framed in every prompt route and tested; it says the model is *told* to treat them as data, and reports what the November 2026 benchmark showed (taken before B-091; re-measured live in B-059) rather than a guarantee |
| L3 | It stays in the environment where Faultmap runs. Portions are sent to the language-model provider you configure, under your own account and key. Values in environment files and recognised credential patterns are redacted first. | C1, C2, C4 | Supported. The statement should also name GitHub and the identity provider as connections (C1) |
| L4 | Your code is treated as untrusted | C9; read-only, path-confined chat tools (TB-1) | Supported as a heading: code is never executed or trusted, and the card text under it is L2 |
| L5 | recognised secrets redacted before any model sees them | C2 | Supported as worded (corrected 2026-12-05 from "secrets"); typed business context is not redacted (G-6, B-093) |
| L6 | Runs in your environment | C1 | Supported |
| L7 | Faultmap in your environment for a quarter. | C1 | Supported |
| L8 | We run the assessment in your environment with your model key. | C1, C4 | Supported as a description of how the service is delivered; not a property of the code |
| L9 | examined · values redacted | C2 | Supported (environment-file values are redacted) |

Not a data claim, but out of date: the FAQ answer "Does it connect to pull requests and ticketing? Not yet." understates the product, since the pull-request check is built.
