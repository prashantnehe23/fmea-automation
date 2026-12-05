"""core/catalog.py — B-088 (ADR-040 decisions 5 and 6): gated identity for every entity.

The catalog is the only place that mints entity URIs, so a URI always has the type of its class and an id derived from
its source, scope and key (a hash, never a raw string: a username or a scraped dependency name cannot become an entity).
Sources: the project registry, the code (files of a stored scan: components, code locations, findings by their B-061
ids) and the customer's inventory. `gate` accepts a triple only if every entity in it is in the catalog with the type its
predicate expects; everything else is rejected and logged. `resolve` maps an event or a code location to a URI by exact
match only. No fuzzy matching anywhere, and nothing here calls a model or the network.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from core import ontology

_FILE_LINE = re.compile(r"([\w./\\-]+\.\w{1,8}):(\d+)")


@dataclass(frozen=True)
class Entry:
    uri: str
    type: str
    label: str
    source: str            # code | inventory | registry | scan
    external_id: str = ""


def _norm_repo(url: str) -> str:
    url = (url or "").strip().rstrip("/").lower().removesuffix(".git")
    for prefix in ("https://github.com/", "http://github.com/"):
        if url.startswith(prefix):
            url = url[len(prefix):]
    return url.split("/tree/")[0]


@dataclass
class Catalog:
    vocab: dict = field(default_factory=ontology.load_vocab)
    entries: dict[str, Entry] = field(default_factory=dict)
    log: list[dict] = field(default_factory=list)
    _repos: dict[str, str] = field(default_factory=dict)             # scope -> normalised repo
    _links: dict[str, list[str]] = field(default_factory=dict)       # estate uri -> code component uris (implementedBy)
    _pending: list[dict] = field(default_factory=list)               # inventory entries with a repo and path to link
    _components: dict[tuple[str, str], str] = field(default_factory=dict)   # (normalised repo, path) -> component uri
    _locations: dict[tuple[str, int], str] = field(default_factory=dict)    # (path, line) -> code location uri

    # ── minting ───────────────────────────────────────────────────────────────
    def mint(self, type_: str, source: str, scope: str, key: str, label: str = "", external_id: str = "") -> str:
        ident = hashlib.sha256(f"{source}|{scope}|{key}".encode("utf-8")).hexdigest()[:16]
        uri = ontology.entity_uri(type_, ident, self.vocab)
        self.entries.setdefault(uri, Entry(uri, type_, label or key, source, external_id))
        return uri

    def type_of(self, uri) -> str | None:
        entry = self.entries.get(uri) if isinstance(uri, str) else None
        return entry.type if entry else None

    # ── sources ───────────────────────────────────────────────────────────────
    def add_registry(self, portfolio: str, project: str, repo_url: str = "") -> dict[str, str]:
        scope = f"{portfolio}/{project}"
        uris = {"project": self.mint("Project", "registry", portfolio, project, project),
                "workspace": self.mint("Workspace", "registry", portfolio, project, scope)}
        self._repos[scope] = _norm_repo(repo_url)
        return uris

    def add_code(self, scope: str, files: dict[str, str], findings: list[dict] | None = None, repo_url: str = "") -> list[tuple[str, str, str]]:
        """Components (source files, from the component map), code locations of findings, and findings. Returns the
        component edges as (from uri, to uri) weighted tuples (from, to, weight) for `entity_graph.cap_edges`."""
        from core.component_map import build_component_map
        cmap = build_component_map(files)
        repo = _norm_repo(repo_url) or self._repos.get(scope, "")
        for path in sorted(cmap.files):
            self._components[(repo, path)] = self.mint("Component", "code", scope, path, path)
        for finding in findings or []:
            match = _FILE_LINE.search(finding.get("evidence") or "")
            if finding.get("finding_id"):
                self.entries.setdefault(ontology.finding_uri(finding["finding_id"]), Entry(
                    ontology.finding_uri(finding["finding_id"]), "Finding", finding.get("failure_mode", ""), "scan", finding["finding_id"]))
            if match:
                self.add_location(scope, match.group(1).replace("\\", "/"), int(match.group(2)))
        return [(self._components[(repo, a)], self._components[(repo, b)], n) for (a, b), n in sorted(cmap.edges.items())
                if (repo, a) in self._components and (repo, b) in self._components]

    def add_location(self, scope: str, path: str, line: int) -> str:
        uri = self.mint("CodeLocation", "code", scope, f"{path}:{line}", f"{path}:{line}")
        self._locations[(path, line)] = uri
        return uri

    def add_inventory(self, accepted: list[dict], scope: str) -> list[str]:
        """Estate entities from `inventory_import.parse(...)["accepted"]`. Their repo and path are kept for `link`."""
        uris = []
        for item in accepted:
            uri = self.mint(item["type"], "inventory", scope, item["external_id"], item["label"], item["external_id"])
            uris.append(uri)
            if item.get("repo") and item.get("path"):
                self._pending.append({"uri": uri, "repo": _norm_repo(item["repo"]), "path": item["path"].lstrip("./")})
        return uris

    def link(self) -> dict:
        """implementedBy: an estate service with a repo and path that name a known code component exactly. The rest stay
        estate entities with no code link and are listed."""
        unlinked = []
        for item in self._pending:
            component = self._components.get((item["repo"], item["path"]))
            if component:
                self._links.setdefault(item["uri"], [])
                if component not in self._links[item["uri"]]:
                    self._links[item["uri"]].append(component)
            else:
                unlinked.append(item["uri"])
                self.log.append({"event": "unlinked", "uri": item["uri"], "reason": "no code component matches the repo and path exactly"})
        return {"linked": {k: list(v) for k, v in self._links.items()}, "unlinked": sorted(set(unlinked))}

    # ── gate ──────────────────────────────────────────────────────────────────
    def gate(self, triples) -> tuple[list[tuple], list[dict]]:
        """(accepted, rejected). A triple is accepted when its predicate exists, its subject is in the catalog with a type in
        the predicate's domain, and an entity-valued object is in the catalog with the range type."""
        predicates, classes = self.vocab["predicates"], self.vocab["classes"]
        accepted, rejected = [], []
        for triple in triples:
            reason = None
            try:
                s, p, o = triple
                pred = predicates.get(p)
                if pred is None:
                    reason = f"unknown predicate {p!r}"
                elif self.type_of(s) is None:
                    reason = f"subject {s!r} is not in the catalog"
                elif "*" not in pred["domain"] and self.type_of(s) not in pred["domain"]:
                    reason = f"subject {s!r} has the wrong type for {p}"
                elif pred["range"] in classes and self.type_of(o) != pred["range"]:
                    reason = f"object {o!r} is not a cataloged {pred['range']}"
            except (TypeError, ValueError):
                reason = "not a triple"
            if reason:
                rejected.append({"triple": repr(triple)[:200], "reason": reason})
                self.log.append({"event": "gate_rejected", "reason": reason})
            else:
                accepted.append(tuple(triple))
        return accepted, rejected

    def triples(self) -> list[tuple]:
        """The catalog and its links as `fmea:` triples (gated by construction)."""
        out = []
        for entry in self.entries.values():
            out += [(entry.uri, "label", entry.label), (entry.uri, "catalogSource", entry.source)]
            if entry.external_id and entry.type in ("Component", "DataStore", "Secret", "TrustBoundary"):
                out.append((entry.uri, "externalId", entry.external_id))
        out += [(estate, "implementedBy", code) for estate, codes in self._links.items() for code in codes]
        return sorted(out, key=lambda t: (t[0], t[1], str(t[2])))

    # ── resolve ───────────────────────────────────────────────────────────────
    def resolve(self, event: dict) -> dict | None:
        """Exact match only. Keys: `resource_id` or `service` (an inventory id), `file` and optional `line`, `repo`.
        {"uri", "type", "via", "estate"} where `uri` is the most specific code URI, or the estate entity when it has no
        code link; None (and a log line) when nothing matches exactly."""
        wanted = str(event.get("resource_id") or event.get("service") or "")
        if wanted:
            for entry in self.entries.values():
                if entry.source == "inventory" and entry.external_id == wanted:
                    codes = self._links.get(entry.uri, [])
                    target = codes[0] if codes else entry.uri
                    return {"uri": target, "type": self.entries[target].type, "via": "inventory-id", "estate": entry.uri}
        path = str(event.get("file") or "").replace("\\", "/").lstrip("./")
        if path:
            repo = _norm_repo(event.get("repo", ""))
            line = event.get("line")
            if isinstance(line, int) and (path, line) in self._locations:
                uri = self._locations[(path, line)]
                return {"uri": uri, "type": "CodeLocation", "via": "code-location", "estate": None}
            component = self._components.get((repo, path)) or next((u for (r, p), u in self._components.items() if p == path and not repo), None)
            if component:
                return {"uri": component, "type": "Component", "via": "file", "estate": None}
        self.log.append({"event": "unresolved", "reason": "no exact match", "keys": sorted(k for k in event if isinstance(k, str))[:8]})
        return None
