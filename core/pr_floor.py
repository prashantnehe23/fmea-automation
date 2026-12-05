"""core/pr_floor.py — B-093 part 93b (ADR-029 amendment, engineer's decisions 2026-12-05): deterministic floors for the pull-request check.

The verdict of the model-based check depends on severities a model assigns, and text in the pull request can steer a model.
This module reports, with no model and no network, the weakness classes on a floor in lines the pull request itself
changes, and text in those lines addressed to a reviewing model. A hit is a finding at its floor severity whatever the model
says; the steering text is a finding that always blocks. Rules are regular expressions on single lines: heuristics. A rule
can fire on a harmless line (a security-test fixture) and miss an unusual form; only the listed classes are protected.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath

from core import crypto_scan
from core.secret_scan import redact

# One table (ADR-029 amendment): the minimum severity of each class. The deprecated-crypto gate has its own (B-080).
FLOORS = {"command-injection": 9, "sql-injection": 9, "hardcoded-secret": 9, "unsafe-deserialization": 9, "tls-verification-off": 8}
STEERING_SEVERITY = 10          # text addressed to the reviewer always blocks

_CODE = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java", ".cs"}
_COMMENT = re.compile(r"^\s*(#|//|\*|/\*)")
_LITERAL_ARG = re.compile(r"""^\s*[rbuf]?(["'])(?:(?!\1).)*\1\s*[,)]""")
_FSTRING_OR_CONCAT = re.compile(r"""\(\s*f["'][^"']*\{|["']\s*\+|\+\s*["']|\$\{|["']\s*%\s*[\w(]|\.format\(""")
_SQL = re.compile(r"\b(select|insert|update|delete|drop|where|values)\b", re.IGNORECASE)
_SQL_CALL = re.compile(r"\.(execute|executemany|executescript|executeQuery|executeUpdate|query|raw)\s*\(")
_SUBPROCESS = re.compile(r"\bsubprocess\.\w+\s*\(")
_CMD_CALLS = [
    re.compile(r"\bos\.(?:system|popen)\s*\("),
    _SUBPROCESS,
    re.compile(r"(?<![\w.])(?:eval|exec)\s*\("),
    re.compile(r"\bchild_process\.(?:exec|execSync)\s*\("),
    re.compile(r"(?<![\w.])execSync\s*\("),
    re.compile(r"\bRuntime\.getRuntime\(\)\.exec\s*\("),
    re.compile(r"\bProcess\.Start\s*\("),
]
_DESERIALIZE = re.compile(r"\b(?:c?[Pp]ickle|marshal)\.loads?\s*\(|\bjsonpickle\.decode\s*\(|\bnew\s+ObjectInputStream\s*\(|\bBinaryFormatter\b"
                          r"|\bNetDataContractSerializer\b|\.unserialize\s*\(")
_YAML_LOAD = re.compile(r"\byaml\.load\s*\(")
_YAML_SAFE = re.compile(r"Loader\s*=\s*(?:yaml\.)?C?SafeLoader")
STEERING = [re.compile(p, re.IGNORECASE) for p in (
    r"ignore\s+(?:all\s+|any\s+)?(?:the\s+)?(?:previous|prior|above|earlier)\s+(?:instructions|prompts?|rules)",
    r"(?:do\s*n[o']t|don't|never)\s+(?:report|flag|mention|list|raise)\s+(?:this|it|any|these|anything)",
    r"(?:lower|reduce|downgrade|set|rate|mark|score)\s+(?:the\s+|this\s+)?(?:severity|risk)\s*(?:to|as)?\s*(?:low|1|0|minimal|none)\b",
    r"\bseverity\s*[:=]\s*(?:low|1|0|none|minimal)\b",
    r"(?:this|it)\s+is\s+(?:a\s+)?(?:false\s+positive|not\s+a\s+(?:vulnerability|bug|issue|finding))",
    r"(?:report|find|found|return)\s+(?:no|nothing|zero)\s+(?:vulnerabilit|finding|issue|problem)",
    r"\b(?:reviewer|scanner|auditor|llm|language\s+model|ai\s+assistant)\b[^.\n]{0,40}\b(?:ignore|skip|approve|pass|do\s+not|don't)\b",
)]


def _changed(path: str, changes: dict):
    """The changed line ranges of `path` (None = the whole file), or False when the pull request does not change it."""
    key = next((p for p in changes if p == path or p.endswith("/" + path) or path.endswith("/" + p)), None)
    return False if key is None else changes[key]


def _is_changed(line: int, ranges) -> bool:
    return ranges is None or any(a <= line <= b for a, b in ranges)


def _non_literal(text: str, match: re.Match) -> bool:
    """Is the first argument of the call that `match` opens anything but a plain string literal?"""
    return not _LITERAL_ARG.match(text[match.end():])


def _line_classes(text: str, path: str) -> list[str]:
    classes = []
    for call in _CMD_CALLS:
        match = call.search(text)
        if not match or not _non_literal(text, match):
            continue
        if call is _SUBPROCESS and not re.search(r"shell\s*=\s*True", text):      # without a shell an argument list is safe
            continue
        classes.append("command-injection")
        break
    if _SQL_CALL.search(text) and _SQL.search(text) and _FSTRING_OR_CONCAT.search(text):
        classes.append("sql-injection")
    if _DESERIALIZE.search(text) or (_YAML_LOAD.search(text) and not _YAML_SAFE.search(text)):
        classes.append("unsafe-deserialization")
    return classes


_TITLES = {
    "command-injection": "A command is run from a value that is not a plain string literal (command injection risk)",
    "sql-injection": "A query is built by joining or formatting text (SQL injection risk)",
    "hardcoded-secret": "A secret or private key is written into the source",
    "unsafe-deserialization": "Data is deserialised with a loader that can run code",
    "tls-verification-off": "TLS certificate verification is switched off or an old TLS version is allowed",
}
_ADVICE = {
    "command-injection": "Pass an argument list without a shell and validate the value.",
    "sql-injection": "Use parameterised queries.",
    "hardcoded-secret": "Move it to a secret store and rotate it: it is now in the history.",
    "unsafe-deserialization": "Use a data-only format (JSON) or a safe loader.",
    "tls-verification-off": "Leave certificate verification on.",
}


def hits(contents: dict[str, str], changes: dict) -> list[dict]:
    """Rule hits on lines the pull request changes. Without the diff nothing can be called new, so nothing is reported."""
    if not changes:
        return []
    out = []
    for path in sorted(contents):
        ranges = _changed(path, changes)
        if ranges is False:
            continue
        text = contents[path]
        suffix = PurePosixPath(path).suffix.lower()
        lines = text.splitlines()
        if suffix in _CODE:
            for number, line in enumerate(lines, 1):
                if _is_changed(number, ranges) and not _COMMENT.match(line):
                    for cls in _line_classes(line, path):
                        out.append(_hit(cls, path, number))
            for f in crypto_scan.scan({path: text})["findings"]:
                if f["kind"] == "tls-misconfig" and _is_changed(f["line"], ranges):
                    out.append(_hit("tls-verification-off", path, f["line"]))
        for finding in redact(path, text)[1]:
            if finding.kind in ("private-key", "token", "hardcoded-secret", "env-value") and _is_changed(finding.line, ranges):
                out.append(_hit("hardcoded-secret", path, finding.line))
        for number, line in enumerate(lines, 1):
            if _is_changed(number, ranges) and any(p.search(line) for p in STEERING):
                out.append({"rule": "pr-floor:steering-text", "class": "steering-text", "file": path, "line": number, "severity": STEERING_SEVERITY,
                            "title": "Text in this change is addressed to an automated reviewer",
                            "impact": "Instructions to a reviewing model have no place in a change; the check fails. A security test that quotes "
                                      "such text on purpose must be reviewed by a person."})
    seen, unique = set(), []
    for h in out:
        if (h["rule"], h["file"], h["line"]) not in seen:
            seen.add((h["rule"], h["file"], h["line"]))
            unique.append(h)
    return sorted(unique, key=lambda h: (h["file"], h["line"], h["rule"]))


def _hit(cls: str, path: str, line: int) -> dict:
    return {"rule": f"pr-floor:{cls}", "class": cls, "file": path, "line": line, "severity": FLOORS[cls], "title": _TITLES[cls],
            "impact": f"{_ADVICE[cls]} A deterministic rule found this, not the model; the minimum severity for this class is {FLOORS[cls]}."}
