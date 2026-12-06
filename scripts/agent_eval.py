"""
scripts/agent_eval.py — B-098 phase 2 (ADR-045): run the fixture evals.

    python -m scripts.agent_eval                           # replay: free, deterministic, safe in CI
    python -m scripts.agent_eval --write-baseline          # store today's replay numbers as the baseline the eval suite checks
    python -m scripts.agent_eval --mode live --model mistral-large-4 --max-usd 2   # manual, before merging a prompt or model change
    python -m scripts.agent_eval --compare 12 40           # per-agent difference between two stored runs of one fixture

A live run needs a ceiling, stops at it, and never goes above the platform's hard limit. Nothing here is scheduled.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from benchmarks.eval_fixtures import default_fixtures
from core import agent_eval

BASELINE = Path(__file__).resolve().parents[1] / "benchmarks" / "eval_baseline.json"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=("replay", "live"), default="replay")
    ap.add_argument("--model")
    ap.add_argument("--reasoning", default="off")
    ap.add_argument("--max-usd", type=float)
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--compare", nargs=2, type=int, metavar=("BEFORE", "AFTER"))
    args = ap.parse_args(argv)
    if args.compare:
        print(json.dumps(agent_eval.compare(*args.compare), indent=2))
        return 0
    try:
        out = agent_eval.run(default_fixtures(model=args.model, reasoning=args.reasoning), mode=args.mode, max_usd=args.max_usd, live_model=args.model)
    except agent_eval.EvalRefused as exc:
        print(f"Not run: {exc}", file=sys.stderr)
        return 2
    if args.write_baseline and args.mode == "replay":
        BASELINE.write_text(json.dumps({r["fixture"]: r["scores"] for r in out["runs"]}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"gate": out["gate"], "runs": [{k: r[k] for k in ("fixture", "split", "status", "eval_run")} for r in out["runs"]]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
