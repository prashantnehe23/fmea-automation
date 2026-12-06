"""core/ontology.py — B-087 part 1 (ADR-040): the `fmea:` ontology as code.

TBox (classes, predicates, controlled vocabularies) is data in docs/ontology/fmea.vocab.json; ABox (instances) is
a list of (subject, predicate, object) triples supplied by callers. Nothing here stores instances.
Output is byte-deterministic: triples are de-duplicated and sorted, and nothing depends on input order.
"""
import hashlib
import json
import re
from pathlib import Path

VOCAB_PATH = Path(__file__).resolve().parent.parent / "docs" / "ontology" / "fmea.vocab.json"
_URI = re.compile(r"fmea:([a-z]+)-([A-Za-z0-9_]+)")


class OntologyError(ValueError):
    """Triples violate the ontology's type system."""


def _sources() -> dict:
    from core import findings, root_cause
    return {"root_cause_domains": lambda: sorted(d["id"] for d in root_cause.domains()),
            "lifecycle_states": lambda: sorted(findings.STATES)}


def load_vocab(path: Path = VOCAB_PATH) -> dict:
    """The vocabulary with controlled vocabularies resolved to sorted value lists."""
    vocab = json.loads(Path(path).read_text(encoding="utf-8"))
    for entry in vocab["vocabularies"].values():
        if "source" in entry:
            entry["values"] = _sources()[entry["source"]]()
    return vocab


def vocab_digest(vocab: dict) -> str:
    """Hash of everything but the version, so any TBox change (including a new root-cause domain) shows up."""
    body = {k: v for k, v in vocab.items() if k != "version"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def entity_uri(cls: str, ident: str, vocab: dict | None = None) -> str:
    vocab = load_vocab() if vocab is None else vocab
    uri = f"fmea:{cls.lower()}-{ident}"
    if cls not in vocab["classes"] or not _URI.fullmatch(uri):
        raise OntologyError(f"cannot build a URI for type {cls!r} with id {ident!r}")
    return uri


def finding_uri(finding_id: str) -> str:
    """The only place a finding URI is built: the stable B-061 finding id (ADR-041), checked by the token function."""
    from core.findings import finding_uri_token
    return entity_uri("Finding", finding_uri_token(finding_id))


def _class_of(uri, vocab) -> str | None:
    m = _URI.fullmatch(uri) if isinstance(uri, str) else None
    return next((c for c in vocab["classes"] if m and c.lower() == m.group(1)), None) if m else None


def _check_value(value, rng: str, vocab: dict) -> bool:
    if rng in vocab["classes"]:
        return _class_of(value, vocab) == rng
    if rng.startswith("vocab:"):
        return isinstance(value, str) and value in vocab["vocabularies"][rng[6:]]["values"]
    spec = vocab["datatypes"][rng]
    ok = {"string": lambda v: isinstance(v, str) and not re.search("[\ud800-\udfff]", v),
          "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
          "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)}[spec["base"]](value)
    return ok and spec.get("min", value) <= value <= spec.get("max", value)


def validate(triples, vocab: dict | None = None) -> None:
    """Raise OntologyError listing every triple that violates the type system."""
    vocab = load_vocab() if vocab is None else vocab
    errors = []
    for t in triples:
        if not isinstance(t, tuple) or len(t) != 3:
            errors.append(f"{t!r}: not a (subject, predicate, object) triple")
            continue
        s, p, o = t
        if not isinstance(s, str) or not _URI.fullmatch(s):
            errors.append(f"{t!r}: malformed subject URI (must be in the fmea: namespace)")
        elif _class_of(s, vocab) is None:
            errors.append(f"{t!r}: unknown type in subject URI")
        elif not isinstance(p, str) or p not in vocab["predicates"]:
            errors.append(f"{t!r}: unknown predicate {p!r}")
        else:
            pred = vocab["predicates"][p]
            if "*" not in pred["domain"] and _class_of(s, vocab) not in pred["domain"]:
                errors.append(f"{t!r}: subject type is outside the domain of {p}")
            if not _check_value(o, pred["range"], vocab):
                errors.append(f"{t!r}: object is outside the range of {p} ({pred['range']})")
    errors += _missing_required(triples, vocab)
    if errors:
        raise OntologyError("; ".join(errors))


def _missing_required(triples, vocab) -> list:
    """ADR-037: an entity of a class listed under "required" (a chain edge) must carry those predicates, wherever it is mentioned."""
    required = vocab.get("required", {})
    uris, have = set(), set()
    for t in triples:
        if isinstance(t, tuple) and len(t) == 3:
            uris.update(x for x in (t[0], t[2]) if isinstance(x, str) and _URI.fullmatch(x))
            if isinstance(t[0], str) and isinstance(t[1], str):
                have.add((t[0], t[1]))
    return [f"{u}: a {cls} needs {p}" for u in sorted(uris) for cls, preds in required.items()
            if _class_of(u, vocab) == cls for p in preds if (u, p) not in have]


def _term(o) -> str:
    """Turtle term for an object; URIs are only ever objects of class-ranged predicates, so the str form is unambiguous per predicate."""
    if isinstance(o, str):
        return '"' + "".join(_ESC.get(c, c if ord(c) >= 32 else f"\\u{ord(c):04x}") for c in o) + '"'
    return repr(o) + "e0" if isinstance(o, float) and "e" not in repr(o) else repr(o)   # xsd:double, as JSON-LD reads native floats


_ESC = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _prepare(triples, vocab):
    """Validate, then return sorted unique (s, p, object-term, is_uri) rows."""
    vocab = load_vocab() if vocab is None else vocab
    triples = list(triples)
    validate(triples, vocab)
    rows = {(s, p, o if vocab["predicates"][p]["range"] in vocab["classes"] else _term(o),
             vocab["predicates"][p]["range"] in vocab["classes"], o) for s, p, o in triples}
    return vocab, sorted(rows, key=lambda r: (r[0], r[1], r[2]))


def to_triples(triples, vocab: dict | None = None) -> str:
    vocab, rows = _prepare(triples, vocab)
    return "".join(f"{s} fmea:{p} {o} .\n" for s, p, o, _, _ in rows)


def _entities(rows, vocab) -> dict:
    """Every entity (subject or object URI), sorted, with its class and its rows (rows are already sorted)."""
    found = {}
    for row in rows:
        found.setdefault(row[0], []).append(row)
        if row[3]:
            found.setdefault(row[2], [])
    return {u: (_class_of(u, vocab), found[u]) for u in sorted(found)}


def to_turtle(triples, vocab: dict | None = None) -> str:
    vocab, rows = _prepare(triples, vocab)
    out = ["@prefix fmea: <urn:fmea:> .\n"]
    for uri, (cls, own) in _entities(rows, vocab).items():
        parts = [f"a fmea:{cls}"] + [f"fmea:{p} {o}" for s, p, o, _, _ in own]
        out.append(f"\n{uri} " + " ;\n    ".join(parts) + " .\n")
    return "".join(out)


def to_jsonld(triples, vocab: dict | None = None) -> str:
    vocab, rows = _prepare(triples, vocab)
    graph = []
    for uri, (cls, own) in _entities(rows, vocab).items():
        node = {"@id": uri, "@type": f"fmea:{cls}"}
        for s, p, o, is_uri, raw in own:
            node.setdefault(f"fmea:{p}", []).append({"@id": raw} if is_uri else raw)
        for key, values in node.items():
            if isinstance(values, list):
                node[key] = values[0] if len(values) == 1 else values
        graph.append(node)
    return json.dumps({"@context": {"fmea": "urn:fmea:"}, "@graph": graph}, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def finding_triples(finding_id: str, name: str, severity=None, occurrence=None, detection=None, domain=None, state=None) -> list:
    """The triples of one finding. A root cause of 'unclassified' means no domain was named, so it adds no triple."""
    uri = finding_uri(finding_id)
    pairs = [("label", name), ("severity", severity), ("occurrence", occurrence), ("detectability", detection),
             ("rootCauseDomain", None if domain == "unclassified" else domain), ("lifecycleState", state)]
    return [(uri, p, v) for p, v in pairs if v is not None]


def registry_triples(rows: list[dict]) -> list:
    """Triples of the registry's findings: the rows of memory.db.get_locked_scenarios."""
    return [t for r in rows for t in finding_triples(
        r["finding_id"], r["failure_mode"], r["severity"], r["occurrence"], r["detection"], state=r.get("state"))]


def scan_triples(result: dict, states: dict | None = None) -> list:
    """Triples of a stored scan's findings (a serialized result); `states` maps finding_id to its registry state."""
    risks = {r["finding_id"]: r for r in result.get("risks") or []}
    causes = {r["finding_id"]: r for r in result.get("root_causes") or []}
    return [t for f in result.get("failures") or [] for t in finding_triples(
        f["finding_id"], f["failure_mode"], risks.get(f["finding_id"], {}).get("severity"),
        risks.get(f["finding_id"], {}).get("occurrence"), risks.get(f["finding_id"], {}).get("detection"),
        causes.get(f["finding_id"], {}).get("primary"), (states or {}).get(f["finding_id"]))]
