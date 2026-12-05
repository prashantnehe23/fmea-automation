# B-073 design — model-call record and replay (ADR-036 Accepted)
Context: `core/llm.py::_create` is the single raw provider call used by `call_llm`, `call_chat`, `stream_chat`. ADR-036 decides the hook sits there.
Impact: new module `core/llm_replay.py`; `_create` and `_get_client` get a mode check (live path unchanged). Consumers: every agent via `call_llm`; B-070/B-074 later. No DB, no API, no UI change.
Settings (env): `FMEA_LLM_MODE` live|record|replay (default live), `FMEA_LLM_RECORDING_DIR`, `FMEA_LLM_REPLAY_SCALE` (default 0.02).
Key = sha256 of canonical JSON of {provider, all request kwargs} (model, messages, token-limit param, sampling, reasoning). Never call order.
Entry (JSON line, `calls.jsonl`): v, key, stage, model, text, finish_reason, refusal, prompt_tokens, completion_tokens, duration_s. No prompt, key, endpoint.
Replay: stub response object; sleep duration*scale in calling thread; miss -> `ReplayMiss` naming stage and key[:12]; `_get_client` returns a stub (no key, no network, but keeps budget.check_before_call).
Coverage: chat and embeddings not covered (ADR decision). Fault injection (ADR point 9) belongs to B-070 where it is first consumed; not built here.
Pinned repo: `benchmarks/recordings/PINNED.json` (FiloSottile/age @ SHA) + `scripts/fetch_pinned_repo.py` (tarball at SHA into git-ignored folder). The real paid recording needs a person with live keys (ADR point 8): unverified here; tests use a recording made through record mode against a fake client.
Criteria -> tests: see plan.md.
