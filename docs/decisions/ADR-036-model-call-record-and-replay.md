# ADR-036: Model-Call Record and Replay for Development and Non-Functional Tests

**Status:** Accepted (engineer, 2026-12-04: "Accept, with my answers"; answers recorded under Decided)  **Date:** 2026-12-04  **Backlog:** B-073 (enables B-070, B-074, B-060, B-071, B-075, B-072, B-078; partly B-076)  **Builds on:** [ADR-026](ADR-026-deployment-model.md) (per-scan usage counters in a ContextVar), [ADR-032](ADR-032-model-selection-and-evals.md) (benchmark and evals)

## Context
The next group of work is non-functional: shorter scans (parallel batches, B-074), reliability (retries B-070, stage checkpoints and resume B-071, durable jobs B-060) and a fast pull-request path (B-075). Each needs many full scans of a large repository to develop and to prove.

Measured on the scan of 2026-12-02 (telemetry run `04341c2c`, four of the stages recorded): about 25 minutes and about USD 0.69. The expensive part of each development run is therefore the wait, not the money. Two further problems: model output differs from run to run, so a change in timing or in findings cannot be told apart from noise; and a developer iterating on parallelism or resume would repeat that scan dozens of times.

Quality of the model's answers is **not** what this work tests. Nothing records or replays model calls today: `benchmarks/run.py` stores final findings only, and unit tests use hand-written fakes with unrealistic sizes and timing.

What the code looks like at the model boundary (`core/llm.py`): `call_llm` builds the request and runs the continuation of cut-off replies, the "ask for the JSON" recovery, JSON salvage, block detection and usage counting around a single function, `_create`, which makes the one raw provider call and returns the provider's response object. Chat uses `call_chat` and `stream_chat`; scenario matching on rescans uses embeddings.

## Decision
1. **Hook at `_create`, the raw provider call, not at `call_llm`.** Continuation, JSON recovery, salvage, block detection and usage counting stay real code in every mode, so they are exercised by tests. The retry and timeout policy of B-070 must sit above this hook so that injected faults reach it; the OpenAI SDK's own internal retries are not part of replay.
2. **Three modes, set by one setting (`FMEA_LLM_MODE`): `live` (default, unchanged), `record`, `replay`.** A recording directory is set separately. `live` must behave exactly as today.
3. **A recording entry is keyed by a hash of provider, model, the full message list, the token-limit parameter, sampling parameters and reasoning parameters. It is never keyed by call order.** Parallel batches issue calls in a different order each run and still find their own reply. Two identical requests share one entry.
4. **An entry stores:** the reply text, finish reason, refusal flag, prompt and completion token counts, the original duration, the model, the pipeline stage (`current_stage()`) and a format version. **It does not store the prompt** (it contains the scanned code) **or any key, header or endpoint.** Entries are JSON lines under one directory per recorded scan, e.g. `benchmarks/recordings/<repo>@<sha>/`.
5. **In `replay`, a key with no entry is an error that names the stage and the first 12 characters of the key. It never falls back to a live call.** No network is opened and no API key is needed: replay supplies a stub client in place of `_get_client`'s real one (which today raises when no key is set).
6. **Simulated time.** In `replay` the call waits for `recorded duration × scale` before returning (`FMEA_LLM_REPLAY_SCALE`; 0 means no wait). The wait happens in the calling thread, so concurrent batches overlap for real and timing and concurrency work can be measured. Replay returns the recorded token counts to the normal usage counters, so spend, budget and telemetry behave as in the recorded run.
7. **Clean state.** A recording and its replays run against a fresh temporary database, cache, learning memory and settings, as `benchmarks/run.py` already does, because those feed the prompts (learning context, locked and previous scenario names). A rescan with locked scenarios is a separate recording.
8. **One pinned repository** (owner/name and commit SHA), chosen by the engineer, with a first recording of one full scan. A second recording of a nearby commit is made when B-076 (incremental scans) needs it. A recording is made by a person, in a Terminal tab (not a managed preview server), with live keys, and costs one real scan.
9. **Faults are injected at the same seam** (a configured error on the Nth call or at a rate) so B-070, B-071 and B-060 can be tested against real-shaped volume. This is an extension of the hook, not a separate mechanism.

## Alternatives considered
- **Hook at `call_llm`:** simpler, but skips continuation, recovery, salvage and usage-counting code, and retries placed above it could not be tested against faults.
- **Hand-written fake model (as in current unit tests):** keeps working for logic tests; cannot give realistic reply sizes, token counts or durations, so it cannot prove a speed-up or a spend figure.
- **HTTP-level recorder (VCR-style library):** covers every call path including embeddings and chat, but adds a dependency, records headers that must be scrubbed of keys, and depends on SDK internals. Revisit if replay must cover chat and embeddings.
- **Live calls on a small model:** no new code, but still slow, still varies run to run and still costs money; it also changes the output sizes the non-functional tests depend on.
- **Do nothing:** every iteration costs about 25 minutes, and timing comparisons stay noisy.

## Consequences
- Development runs of B-070, B-074, B-060, B-071, B-072 and B-078 are free, offline, deterministic and fast at a small scale. "Same findings as before" becomes a real test.
- **Replay is an exact match.** A change that alters a prompt (B-075's diff-only context, B-077's terse formats, any prompt edit) needs a new recording, one paid scan each time. Recordings for changed code (B-076) need the second commit's recording.
- A stage, a model or a reasoning-setting change misses the recording, and the error says so; it does not spend money.
- Replay does not show real provider latency variance, rate limits (tokens per minute) or genuine API errors. Those stay with an occasional live run and with injected faults.
- Replay says nothing about quality. Findings are only compared with the recording of the same code.
- Wall-clock assertions in tests can be flaky. Use a small scale with a tolerance; a virtual clock is the fallback if that proves unreliable.
- **Questions that were open (answers under Decided):** which repository and commit to pin; whether the snapshot is committed or fetched by a script (committing third-party source adds size and licence questions; fetching needs the network once on a fresh machine); whether chat calls and embeddings are covered now; the default replay scale and tolerance for timing tests.
- Recordings are about the size of the replies (a few hundred KB per scan) and hold no source, prompt or key. A test with planted secrets must prove it.

## Decided
Accepted with the nine points above as written, and these answers (engineer, 2026-12-04):
1. **Pinned repository: the one from the slow scan of 2026-12-02**, `github.com/FiloSottile/age` (public), at commit `27282b6f4feedd127d810e21e119d1ca61fcbadb` (committed 2026-12-01T13:59:55Z). The scan fetched the branch tip, not a SHA, so no commit was recorded with it; this is the last commit on `main` before the scan started (GitHub API, 2026-12-04). It is **not yet checked file for file** against the sources stored for that scan (`scan_sources`); the fetch script (B-073) must do that check before the recording is made, and the SHA is changed here if it differs.
2. **Snapshot: fetched by script** from the SHA into a git-ignored folder; only the SHA and the recordings are committed.
3. **Chat calls and embeddings are not covered now.** Added when B-076 needs rescans with locked scenarios.
4. **Replay scale 1/50 with a ±25% tolerance** for timing tests; a virtual clock is the fallback if that proves flaky.


## Amendment 2026-12-05 (B-092)
Record mode is refused unless `FMEA_LLM_ALLOW_RECORD=1` is also set, at start-up and before any call is recorded (`core/llm_replay.py::check_mode`). A recorded reply can quote scanned code, so recordings are made from public repositories only. Replay and live are unaffected.
