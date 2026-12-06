"""
core/pr_scope.py — B-075: what the pull-request fast path examines: the changed files and their direct dependents.

A direct dependent is a file with a resolved call into a file the pull request changed (core/code_index.py edges, no model).
Only files the check already fetched are searched, and only languages the index reads (Python, Java, C#, TypeScript and
JavaScript, Go) have dependents; the result says when it did not look.
"""

from __future__ import annotations

from collections import Counter
from pathlib import PurePosixPath

from core.code_index import _EXT, build_index

MAX_DEPENDENTS = 20        # the most that are added; the busiest callers first, so one hub file cannot pull in a repository


def dependents(contents: dict[str, str], changed: set[str]) -> tuple[list[str], dict]:
    """(dependent files, notes): the files that call into changed code, and what could not be looked at."""
    readable = {p: t for p, t in contents.items() if PurePosixPath(p).suffix.lower() in _EXT}
    changed_readable = changed & set(readable)
    notes = {"unsupported_changed": sorted(p for p in changed if p in contents and p not in readable), "capped": 0}
    if not changed_readable:
        return [], notes
    edges = Counter(c.caller_file for c in build_index(readable).edges()
                    if c.callee_file in changed_readable and c.caller_file not in changed)
    ordered = [path for path, _ in sorted(edges.items(), key=lambda kv: (-kv[1], kv[0]))]
    notes["capped"] = max(0, len(ordered) - MAX_DEPENDENTS)
    return ordered[:MAX_DEPENDENTS], notes
