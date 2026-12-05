# B-070 design
Retry wrapper in `core/llm.py::_create` around the old body (`_attempt`), above the B-073 seam so injected faults reach it. Transient = RateLimit, Timeout, Connection, 5xx. Not retried: auth, bad request, ProviderBlocked, BudgetReached (BaseException), ReplayMiss.
Settings (env): FMEA_LLM_MAX_ATTEMPTS (4), FMEA_LLM_BACKOFF_S (2, exponential with jitter), FMEA_LLM_TIMEOUT_S (300). Client timeout set and SDK retries off (max_retries=0) so there is one policy.
Final error `LLMCallFailed` names stage and attempts, chained to the provider error; `scan_error_event` unwraps it so users keep today's messages.
Each failed try: +1 call in the scan's counters (`get_retry_count`) and a telemetry row `<stage>:retry` (no schema change). A failed try has no known token count, so spend dollars are not added.
Fault injection extends `core/llm_replay.py` (FMEA_LLM_FAULT_NTH / _RATE / _SEED / _KIND), active only in record/replay.
ReplayMiss: recorded in a per-stage ContextVar list; `agent_span` re-raises it at stage end, so swallowing agents still fail the stage (1 site, no agent edits).
