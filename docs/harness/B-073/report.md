# B-073 report
Evidence: full suite `1045 passed` (before change 1037; +8 new in `tests/test_b073_record_replay.py`). Criteria -> tests are listed in `docs/BACKLOG.md` B-073.
Unverified: the real paid recording of FiloSottile/age at the pinned SHA and the SHA check against `scan_sources` (needs live keys and the engineer's database). Frontend/docker CI jobs not run locally.
Review: self-review only (no independent subagent). Minor: `ReplayMiss` is a RuntimeError, so an agent that catches Exception around a call could hide a miss; make it a BaseException if that shows up in B-070/B-074.
Release notes: default mode is live and unchanged. Set `FMEA_LLM_MODE=record|replay`, `FMEA_LLM_RECORDING_DIR`, `FMEA_LLM_REPLAY_SCALE` (default 0.02). Rollback: revert the commit. Monitor: nothing in production.

Follow-up (2026-12-05, flaky CI run on macOS): `test_replay_duration_follows_scale` measured the wall clock (0.47 s against a 0.4625 s bound on a loaded runner). It now patches the sleep `core/llm_replay` uses and asserts it was asked to wait recorded duration x scale (0.25 s for a 0.5 s recording at scale 0.5, exact to 1e-9), with the recorded duration set to a known value; no tolerance was widened, no wall-clock assertion remains in it. The simulated-latency criterion in BACKLOG B-073 still points at this test.
