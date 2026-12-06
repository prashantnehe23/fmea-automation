"""
core/pr_check.py — B-012 (ADR-029): the verdict for one pull request.

The pull request's head is scanned in one quick pass (changed files first) without touching the project's
record: the registry, its history, the scan log and the caches stay as the default branch left them. The
findings are compared with that record: a finding the project already knows is not reported again; one it
does not know is new; one that was marked fixed and is back is regressed. The check fails on a new or
regressed finding at or above the project's severity threshold, and stops at its USD budget.
"""

from __future__ import annotations

import re
import threading
import urllib.parse

import memory.db as db
from core import budget, crypto_scan, pr_floor, pr_scope
from core.provider_block import ProviderBlocked, blocked_message
from core.findings import finding_identity
from core.github_fetcher import RepoAccessError, fetch_contents, fetch_pr_changes, list_repo
from core.scan_scope import MAX_BYTES, build_scan_input, plan_batches, summarise_manifest
from core.untrusted import sanitize_text
from core.workspace import WorkspaceContext
from memory import spend_log
from workflows.fmea_pipeline import run_fmea

_LOCATION = re.compile(r"([\w./\\-]+\.\w{1,8}):(\d+)")
MAX_CONCURRENT_PER_PROJECT = 2          # checks running at once for one project: each may spend its whole budget
_active: dict[int, int] = {}
_active_lock = threading.Lock()


class PrCheckError(Exception):
    """The check could not run; `status` is the HTTP status to answer with."""

    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def _location(evidence: str | None) -> tuple[str | None, int | None]:
    m = _LOCATION.search(evidence or "")
    return (m.group(1).replace("\\", "/"), int(m.group(2))) if m else (None, None)


def _md(text: str | None, limit: int = 160) -> str:
    """Model text made safe to post as a comment: no mentions, links, images, HTML or markdown, bounded length."""
    flat = re.sub(r"<[^>]*>", " ", " ".join(str(text or "").split()))
    flat = flat.replace("@", "@\u200b")                                  # a zero-width space defuses @mentions
    flat = re.sub(r"([\\`*_\[\]()#!|~<>])", r"\\\1", flat)
    flat = re.sub(r"https?://", "", flat, flags=re.IGNORECASE)
    return flat[:limit] + ("…" if len(flat) > limit else "")


def _known_elsewhere(f, snapshot_failures: list[dict]) -> bool:
    """Is this head finding one the default branch's last scan already had, under another name or place?
    Same code quote, or the same file with a similar name. Guards against blocking a merge on a renamed old finding."""
    key, (path, _) = finding_identity(f.evidence), _location(f.evidence)
    words = set(re.findall(r"[a-z0-9]+", f.failure_mode.lower()))
    for old in snapshot_failures:
        old_key = finding_identity(old.get("evidence"))
        if key and old_key and key == old_key:
            return True
        old_path, _ = _location(old.get("evidence"))
        old_words = set(re.findall(r"[a-z0-9]+", str(old.get("failure_mode", "")).lower()))
        if path and old_path == path and words and old_words and len(words & old_words) / len(words | old_words) >= 0.5:
            return True
    return False


DIFF_MARGIN = 3        # lines around a changed range that still count as touched by the pull request


def _in_diff(item: dict, changes: dict) -> bool:
    """Does a finding sit in code the pull request changed? Without diff information everything counts."""
    if not changes or not item["file"] or not item["line"]:
        return True
    key = next((p for p in changes if p == item["file"] or p.endswith("/" + item["file"]) or item["file"].endswith("/" + p)), None)
    if key is None:
        return False
    ranges = changes[key]
    return ranges is None or any(a - DIFF_MARGIN <= item["line"] <= b + DIFF_MARGIN for a, b in ranges)


def _finding(f, risk, owner: str, repo: str, sha: str) -> dict:
    path, line = _location(f.evidence)
    url = (f"https://github.com/{owner}/{repo}/blob/{urllib.parse.quote(sha)}/{urllib.parse.quote(path)}#L{line}"
           if path and line else None)
    return {"failure_mode": f.failure_mode, "severity": risk.severity, "occurrence": risk.occurrence,
            "detection": risk.detection, "rpn": risk.rpn, "priority": risk.priority, "impact": f.business_impact,
            "evidence": f.evidence, "file": path, "line": line, "url": url}


def _crypto_gate(contents: dict, changes: dict, owner: str, repo: str, sha: str, severity: int) -> list[dict]:
    """B-080 phase 1 (ADR-038): a deprecated primitive on a line the pull request touches fails the check. Deterministic: no
    model, so it holds when the budget is reached. Without the diff nothing can be called new, so nothing is reported."""
    if not changes:
        return []
    out = []
    for f in crypto_scan.scan(contents)["findings"]:
        if f["kind"] != "deprecated-primitive":                     # the other kinds carry no citation or migration path
            continue
        item = {"failure_mode": f["title"], "severity": severity, "occurrence": None, "detection": None, "rpn": None, "priority": None,
                "impact": "Cites " + ", ".join(f["cites"]) + ". " + f["migration"], "evidence": f"{f['file']}:{f['line']}",
                "file": f["file"], "line": f["line"], "rule": "crypto-deprecated-primitive",
                "url": f"https://github.com/{owner}/{repo}/blob/{urllib.parse.quote(sha)}/{urllib.parse.quote(f['file'])}#L{f['line']}"}
        if _in_diff(item, changes):
            out.append(item)
    return out


def _floor_gate(contents: dict, changes: dict, owner: str, repo: str, sha: str) -> list[dict]:
    """B-093 (ADR-029 amendment): classes on a severity floor, and text addressed to a reviewing model, in the lines this pull
    request changes. Deterministic: no model, so a diff cannot talk its way past it and it holds when the budget is reached."""
    return [{"failure_mode": h["title"], "severity": h["severity"], "occurrence": None, "detection": None, "rpn": None, "priority": None,
             "impact": h["impact"], "evidence": f"{h['file']}:{h['line']}", "file": h["file"], "line": h["line"], "rule": h["rule"],
             "url": f"https://github.com/{owner}/{repo}/blob/{urllib.parse.quote(sha)}/{urllib.parse.quote(h['file'])}#L{h['line']}"}
            for h in pr_floor.hits(contents, changes)]


def _overrule(deterministic: list[dict], model_items: list[dict]) -> list[dict]:
    """The model's findings at a place a deterministic rule already reported (same file, within three lines) are replaced by
    the rule's finding when the model rated them no higher than the rule's floor; where it rated lower, the comment says so.
    A model finding rated above the floor is never replaced: a floor only raises a verdict, it never lowers one. Returns the
    replaced ones."""
    replaced = []
    for rule_item in deterministic:
        for item in model_items:
            if item["file"] == rule_item["file"] and abs((item["line"] or 0) - rule_item["line"]) <= 3 and item["severity"] <= rule_item["severity"]:
                if item not in replaced:
                    replaced.append(item)
                if (item["severity"] < rule_item["severity"] and rule_item["rule"] != "pr-floor:steering-text"
                        and "The model rated" not in rule_item["impact"]):
                    rule_item["impact"] += f" The model rated this place severity {item['severity']}; the rule's floor applies."
    return replaced


def _row(item: dict) -> str:
    if item.get("rule"):
        where = f"[`{item['file']}:{item['line']}`]({item['url']})"
        return f"- **{_md(item['failure_mode'], 100)}** (deterministic rule {_md(item['rule'], 40)}, severity {item['severity']}) at {where}: {_md(item['impact'], 400)}"
    where = f"[`{item['file']}:{item['line']}`]({item['url']})" if item["url"] else "location not cited"
    return f"- **{_md(item['failure_mode'], 100)}** (severity {item['severity']}, RPN {item['rpn']}) at {where}: {_md(item['impact'])}"


def _comment(out: dict) -> str:
    blocks = []
    for title, items in (("New findings", out["new"]), ("Findings that came back after being fixed", out["regressed"])):
        if items:
            blocks.append(f"**{title}**\n" + "\n".join(_row(i) for i in items))
    if out["notices"]:
        blocks.append("**Notes**\n" + "\n".join(f"- {n}" for n in out["notices"]))
    if out["budget_reached"]:
        what = f"time budget of {out['time_budget_s']} seconds" if out["time_reached"] else f"budget of ${out['budget_usd']:.2f}"
        blocks.append(f"The check's {what} was reached"
                      + (": the findings above are partial." if blocks else " before the code could be fully examined, so it passes without a verdict on the code."))
        if out["model_pass_unfinished"]:
            blocks.append("**Not examined by the model pass**\n" + ", ".join(f"`{_md(p, 60)}`" for p in out["model_pass_unfinished"][:10])
                          + (", …" if len(out["model_pass_unfinished"]) > 10 else ""))
        if out["found_not_used"]:
            blocks.append("Found before the budget ran out, not scored and not used for the verdict: "
                          + "; ".join(_md(n, 80) for n in out["found_not_used"][:5]) + ("; …" if len(out["found_not_used"]) > 5 else ""))
    if not blocks:
        return ""
    head = "### FMEA check: " + ("failed" if out["verdict"] == "fail" else "passed" if (out["new"] or out["regressed"]) else "notes")
    foot = (f"_Examined {out['examined']} files, {out['not_examined']} not examined. "
            f"Cost ${out['cost_usd']:.2f} of ${out['budget_usd']:.2f}._")
    return "\n\n".join([head, *blocks, _depth_line(out), foot])


FAST_SKIPS = "controls, root cause, remediation, validation and exploit-chain linking"


def _depth_line(out: dict) -> str:
    """B-075: which depth ran and what it left out, so nobody mistakes a fast check for a full scan."""
    if out["depth"] != "fast":
        return "_Depth: full._"
    scope = f"the changed files and {len(out['dependents'])} direct dependent file(s)" if out["changed_known"] else "the whole checkout (no diff was available)"
    notes = []
    if out["dependents_capped"]:
        notes.append(f"{out['dependents_capped']} more dependent(s) were not added")
    if out["dependents_unsupported"]:
        notes.append(f"dependents of {len(out['dependents_unsupported'])} changed file(s) in a language the index does not read were not looked for")
    return f"_Depth: fast ({scope}; {FAST_SKIPS} skipped" + (f"; {'; '.join(notes)}" if notes else "") + ") — severities are not validated._"


def _result(verdict: str, summary: str, **extra) -> dict:
    base = {"verdict": verdict, "summary": summary, "new": [], "regressed": [], "notices": [], "outside_changes": 0, "comment_markdown": "",
            "budget_reached": False, "budget_usd": None, "cost_usd": 0.0, "examined": 0, "not_examined": 0,
            "depth": "full", "time_budget_s": None, "time_reached": False, "model_pass_unfinished": [], "found_not_used": [],
            "dependents": [], "dependents_capped": 0, "dependents_unsupported": [], "changed_known": False}
    return {**base, **extra}


def run_pr_check(owner: str, repo: str, head_sha: str, pr_number: int | None = None,
                 budget_usd: float | None = None, time_budget_s: int | None = None, depth: str = "fast") -> dict:
    project = db.find_project_by_repo(owner, repo)
    if project is None:
        raise PrCheckError(f"No project is linked to github.com/{owner}/{repo}. Add the repository to a project first.", 404)
    config = db.get_pr_check_config(project["id"])
    # The project's budget is the ceiling: a request may ask for less, never more
    limit = float(min(budget_usd, config["budget_usd"]) if budget_usd is not None else config["budget_usd"])
    seconds = int(min(time_budget_s, config["time_budget_s"]) if time_budget_s is not None else config["time_budget_s"])      # B-075
    if not config["enabled"]:
        return _result("pass", "The pull-request check is disabled for this project.", budget_usd=limit)
    baseline = db.get_locked_scenarios(project["workspace_id"]) if project["workspace_id"] else []
    if not baseline:
        message = ("No baseline yet: scan the default branch of this project once so that new findings can be told from "
                   "existing ones. Until then this check cannot report anything.")
        out = _result("pass", message, budget_usd=limit, notices=[message])
        out["comment_markdown"] = _comment(out)
        return out
    if project["workspace_id"]:                  # B-063: the project's daily spend ceiling covers checks too
        try:
            limit = min(limit, budget.day_allowance(project["workspace_id"]))
        except budget.DailyLimitReached as exc:
            out = _result("neutral", f"{exc} No verdict on this pull request's code.", budget_usd=limit, daily_limit_reached=True,
                          notices=[str(exc)])
            out["comment_markdown"] = _comment(out)
            return out
    states = {r["finding_id"]: r.get("state", "confirmed") for r in baseline}          # by finding id (B-089)
    snapshot = db.get_latest_snapshot(project["workspace_id"])
    known = ((snapshot or {}).get("findings") or {}).get("failures") or []
    with _active_lock:
        if _active.get(project["id"], 0) >= MAX_CONCURRENT_PER_PROJECT:
            raise PrCheckError("Checks for this project are already running; try again when one has finished.", 429)
        _active[project["id"]] = _active.get(project["id"], 0) + 1
    try:
        return _run(owner, repo, head_sha, pr_number, project, config, limit, states, known, seconds, depth)
    finally:
        with _active_lock:
            _active[project["id"]] -= 1


def _run(owner, repo, head_sha, pr_number, project, config, limit, states, known, seconds, depth) -> dict:

    try:
        _, entries, _ = list_repo(f"https://github.com/{owner}/{repo}/tree/{head_sha}")
        try:
            changes = fetch_pr_changes(owner, repo, pr_number) if pr_number else {}
        except Exception:
            changes = {}                                      # without the diff every finding is reported
        changed = set(changes)
        included = [e for e in entries if e.included]
        planned, _ = plan_batches(included, MAX_BYTES, 1, boost=changed)
        ref = _ref(owner, repo, head_sha)
        contents, _errors = fetch_contents(ref, [e.path for b in planned for e in b])
    except RepoAccessError as exc:
        raise PrCheckError(exc.message, 502) from exc
    fast_scope = {"dependents": [], "capped": 0, "unsupported": []}
    if depth == "fast" and changed:                      # B-075: the changed files and the files that call into them
        deps, notes = pr_scope.dependents(contents, changed)
        keep = (changed & set(contents)) | set(deps)
        contents = {p: t for p, t in contents.items() if p in keep}
        fast_scope = {"dependents": deps, "capped": notes["capped"], "unsupported": notes["unsupported_changed"]}
    scan_input = build_scan_input(contents, entries, max_batches=1, boost=changed)
    scope = {"manifest": scan_input.manifest, "summary": summarise_manifest(scan_input.manifest),
             "secrets": scan_input.secret_findings}
    skipped = [m for m in scan_input.manifest if m["path"] in changed and m["status"] != "examined"]
    workspace = WorkspaceContext(
        customer=project["portfolio_name"], project=project["name"], function="",
        business_tier=project["business_tier"], user_type=project["user_type"],
        business_context=sanitize_text(scan_input.readme_text, 2000) if scan_input.readme_text else "",
        customer_learning=False)

    crypto = _crypto_gate(contents, changes, owner, repo, head_sha, config["fail_severity"]) + _floor_gate(contents, changes, owner, repo, head_sha)
    result = None
    found_not_used: list[str] = []
    with budget.spend_limit(limit, seconds) as tracker:
        try:
            result = run_fmea(scan_input.code, max_failure_modes=None, force_rerun=True, workspace=workspace,
                              scope=scope, persist=False, keep_partial=True, depth=depth)
            if result.get("budget_reached"):             # B-075: what was found is named, not used for the verdict
                found_not_used = [f.failure_mode for f in result.get("failures", [])]
                result = None
        except budget.BudgetReached:
            result = None
        except ProviderBlocked as exc:
            raise PrCheckError(blocked_message(exc, "check"), 502) from None
        finally:
            if project["workspace_id"]:
                spend_log.add_spend(project["workspace_id"], tracker.spent_usd)     # B-063
    out = _result("pass", "", budget_usd=limit, cost_usd=round(tracker.spent_usd, 4), budget_reached=tracker.reached,
                  examined=scope["summary"]["examined"], not_examined=scope["summary"]["not_examined"], depth=depth, time_budget_s=seconds,
                  time_reached=tracker.timed_out, found_not_used=found_not_used, dependents=fast_scope["dependents"],
                  dependents_capped=fast_scope["capped"], dependents_unsupported=fast_scope["unsupported"], changed_known=bool(changed))
    if skipped:
        shown = ", ".join(f"`{_md(m['path'], 60)}` ({m['reason']})" for m in skipped[:5])
        out["notices"].append(f"{len(skipped)} file(s) changed by this pull request were not examined: {shown}"
                              + (", …" if len(skipped) > 5 else "") + ".")
    if result is None:
        out["model_pass_unfinished"] = [m["path"] for m in scan_input.manifest if m["status"] == "examined"]
        out["summary"] = ((f"Time budget reached ({seconds} s)" if tracker.timed_out else f"Budget reached (${limit:.2f})")
                          + " before the check could finish: passing without a verdict on the code.")
        if crypto:
            out["new"] = crypto
            blocking = [i for i in crypto if i["severity"] >= config["fail_severity"]]
            out["verdict"] = "fail" if blocking else "pass"
            out["summary"] = f"{len(crypto)} deterministic finding(s), {len(blocking)} at severity {config['fail_severity']} or above (budget reached before the model pass)."
        out["comment_markdown"] = _comment(out)
        return out

    risks = {r.finding_id: r for r in result["risks"]}
    by_id = {f.finding_id: f for f in result["failures"]}
    new_ids = [i for i in by_id if i not in states and not _known_elsewhere(by_id[i], known)]
    regressed_ids = [i for i in by_id if states.get(i) == "fixed"]
    candidates_new = [_finding(by_id[i], risks[i], owner, repo, head_sha) for i in new_ids if i in risks]
    candidates_regressed = [_finding(by_id[i], risks[i], owner, repo, head_sha) for i in regressed_ids if i in risks]
    # A model reads the whole head and finds things the baseline run did not mention under that name. Only
    # findings in code this pull request touched are the pull request's: the rest are counted, not reported.
    in_new = [i for i in candidates_new if _in_diff(i, changes)]
    in_regressed = [i for i in candidates_regressed if _in_diff(i, changes)]
    replaced = _overrule(crypto, in_new + in_regressed)                      # B-093: a rule's finding stands in for the model's at that place
    out["new"] = crypto + [i for i in in_new if i not in replaced]
    out["regressed"] = [i for i in in_regressed if i not in replaced]
    out["outside_changes"] = len(candidates_new) + len(candidates_regressed) - len(in_new) - len(in_regressed)
    blocking = [i for i in out["new"] + out["regressed"] if i["severity"] >= config["fail_severity"]]
    out["verdict"] = "fail" if blocking else "pass"
    if blocking:
        out["summary"] = f"{len(blocking)} new or regressed finding(s) at severity {config['fail_severity']} or above."
    elif out["new"] or out["regressed"]:
        out["summary"] = "New or regressed findings below the failure threshold."
    else:
        out["summary"] = "No new or regressed findings."
    if out["outside_changes"]:
        out["summary"] += f" {out['outside_changes']} other new-looking finding(s) outside the changed lines were not reported."
    if tracker.reached:
        out["summary"] += " Budget reached: the result may be incomplete."
    out["comment_markdown"] = _comment(out)
    return out


def _ref(owner: str, repo: str, sha: str):
    from core.github_fetcher import RepoRef
    return RepoRef(owner=owner, repo=repo, branch=sha)
