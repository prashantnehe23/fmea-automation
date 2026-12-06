# B-068 design
ADR-046 (accepted 2026-12-06). One table, `outcome_events`, written in the sinks that already record each human decision, on the same connection. Agent, model and prompt version are filled by a SQL subselect on the ADR-045 trace. Metrics are computed on read by `core/outcomes.py`. No backfill, no learning-memory change, no per-person view.
