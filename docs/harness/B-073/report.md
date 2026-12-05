# B-073 report
Evidence: full suite `1045 passed` (before change 1037; +8 new in `tests/test_b073_record_replay.py`). Criteria -> tests are listed in `docs/BACKLOG.md` B-073.
Unverified: the real paid recording of FiloSottile/age at the pinned SHA and the SHA check against `scan_sources` (needs live keys and the engineer's database). Frontend/docker CI jobs not run locally.
Review: self-review only (no independent subagent). Minor: `ReplayMiss` is a RuntimeError, so an agent that catches Exception around a call could hide a miss; make it a BaseException if that shows up in B-070/B-074.
Release notes: default mode is live and unchanged. Set `FMEA_LLM_MODE=record|replay`, `FMEA_LLM_RECORDING_DIR`, `FMEA_LLM_REPLAY_SCALE` (default 0.02). Rollback: revert the commit. Monitor: nothing in production.
