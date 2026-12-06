"""
benchmarks/eval_fixtures.py — B-098 phase 2 (ADR-045): the labelled fixtures the eval runner (core/agent_eval.py) scores.

- The three synthetic chain repositories of B-079 (tests/chain_fixtures.py): the linker's own answer is scripted, so the linker's
  verification, composition and scoring run for real. Agent `linker`.
- The six seeded benchmark repositories of B-026 (truth.json, signed off): replay re-scores a stored benchmark result file (a paid run
  that was recorded); live scans the repository with the real model. Agents `saboteur` and `actuary`.
New fixtures are added here with a split tag. The pinned reference repository joins when its recording exists (B-059).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from benchmarks.report import _metrics
from benchmarks.score import load_repo_files, load_truth, score_scan
from core.agent_eval import Fixture

ROOT = Path(__file__).resolve().parents[1]
REPOS_DIR = Path(__file__).resolve().parent / "repos"
RESULTS_DIR = Path(__file__).resolve().parent / "results"
DEFAULT_RECORDING = RESULTS_DIR / "baseline-mistral-medium-latest-off-20261109-180247.json"
_COUNTS = ("truth", "findings", "matched", "matched_findings", "catastrophic", "caught_catastrophic", "placed", "with_path", "traced",
           "valid_evidence", "line_on_target")


def _chain_module():
    sys.path.insert(0, str(ROOT / "tests"))
    import chain_fixtures
    return chain_fixtures


def _chain_scores(name: str) -> dict:
    """The linker on one synthetic repository: chains found against the labelled chains, the planted edge, the evidence, the scores."""
    from core import chain_linker
    fx = _chain_module().FIXTURES[name]
    result, stats = chain_linker.link(fx["nodes"], fx["files"], lambda prompt, max_tokens: fx["answer"])
    found, labelled = [tuple(c["findings"]) for c in result["chains"]], [tuple(c) for c in fx["chains"]]
    hits = len(set(found) & set(labelled))
    edges = {(e["from"], e["to"]) for e in result["edges"]}
    quotes = [(ev, fx["files"].get(ev["file"], "")) for e in result["edges"] for ev in e["evidence"]]
    valid = sum(1 for ev, text in quotes if ev["quote"].split() and ev["quote"].split()[0] in (text.splitlines()[ev["line"] - 1] if 0 < ev["line"] <= len(text.splitlines()) else ""))
    exact = [1.0 if (c["severity"], c["occurrence"], c["detectability"]) == fx["rpn"].get(tuple(c["findings"])) else 0.0 for c in result["chains"]]
    return {"linker": {"chain_recall": round(hits / len(labelled), 4), "chain_precision": round(hits / len(found), 4) if found else 0.0,
                       "planted_edge_rejected": 0.0 if (fx["planted"][0], fx["planted"][1]) in edges else 1.0,
                       "evidence_validity": round(valid / len(quotes), 4) if quotes else 0.0,
                       "chain_score_exact": round(sum(exact) / len(exact), 4) if exact else 0.0}}


def _seeded_scores(repo: str, recording: Path) -> dict:
    data = json.loads(Path(recording).read_text(encoding="utf-8"))
    truth, files = load_truth(REPOS_DIR / repo), load_repo_files(REPOS_DIR / repo)
    runs = [r for r in data["repos"][repo]["runs"] if not r["error"]]
    if not runs:
        return {}
    totals: dict[str, int] = {}
    for r in runs:
        for k, v in score_scan(r["findings"], truth, files)["counts"].items():
            if k in _COUNTS:
                totals[k] = totals.get(k, 0) + v
    m = _metrics(totals)
    return {"saboteur": {k: m[k] for k in ("recall", "precision", "catastrophic_recall", "evidence_validity", "line_accuracy") if m[k] is not None},
            "actuary": {k: m[k] for k in ("placement",) if m[k] is not None}}


def _seeded_live(repo: str, model: str, reasoning: str):
    def live() -> dict:
        from benchmarks.run import read_api_keys, run_once
        run = run_once(REPOS_DIR / repo, model, reasoning, 0, read_api_keys())
        if run["error"]:
            raise RuntimeError(f"{repo}: {run['error']}")
        truth, files = load_truth(REPOS_DIR / repo), load_repo_files(REPOS_DIR / repo)
        counts = {k: v for k, v in score_scan(run["findings"], truth, files)["counts"].items() if k in _COUNTS}
        m = _metrics(counts)
        return {"saboteur": {k: m[k] for k in ("recall", "precision", "catastrophic_recall", "evidence_validity", "line_accuracy") if m[k] is not None},
                "actuary": {k: m[k] for k in ("placement",) if m[k] is not None}}
    return live


def default_fixtures(recording: Path = DEFAULT_RECORDING, model: str | None = None, reasoning: str = "off") -> list[Fixture]:
    """Every fixture there is, with its split tag. Nine today (so the split is recorded, not yet enforced)."""
    data = json.loads(Path(recording).read_text(encoding="utf-8"))
    recorded_model = data.get("meta", {}).get("model", "unknown")
    fixtures = [Fixture(name=f"chain:{n}", split="dev", kind="synthetic", model="canned", recording="canned answer in tests/chain_fixtures.py",
                        replay=(lambda n=n: _chain_scores(n))) for n in sorted(_chain_module().FIXTURES)]
    for repo in sorted(data["repos"]):
        fixtures.append(Fixture(name=f"seeded:{repo}", split="dev", kind="seeded", model=recorded_model, recording=Path(recording).name,
                                replay=(lambda repo=repo: _seeded_scores(repo, recording)),
                                live=_seeded_live(repo, model, reasoning) if model else None))
    return fixtures
