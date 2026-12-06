"""B-079 (b): Go in the code index (ADR-025, ADR-037 decision 7).

  AC1  symbols (functions, methods with their receiver type, types) with file:line
  AC2  receiver-aware call edges through struct fields; imported packages are external
  AC3  entry points for net/http, gin and echo, with group prefixes, and main
  AC4  sql / file / command sinks
  AC5  unparseable Go does not raise
"""
from pathlib import Path

import pytest

from core.code_index import build_index

ROOT = Path(__file__).parent / "fixtures" / "code_index_go"


def load(name):
    return build_index({f"{name}/{p.name}": p.read_text() for p in (ROOT / name).glob("*.go")})


def routes(index):
    return sorted((e.kind, e.route, e.symbol) for e in index.entry_points)


def edge(index, caller, callee):
    return [c for c in index.edges() if c.caller == caller and c.callee == callee]


def test_symbols_carry_the_receiver_type_and_the_line():
    index = load("nethttp")
    find = index.find_definition("Repo.Find")
    assert [(s.kind, s.cls, s.line) for s in find] == [("method", "Repo", 14)]
    assert [s.kind for s in index.find_definition("Repo")] == ["class"]
    assert [(s.kind, s.cls) for s in index.find_definition("export")] == [("function", "")]


def test_calls_resolve_through_struct_fields_and_receivers():
    index = load("nethttp")
    assert edge(index, "getUser", "Get")[0].callee_class == "Service"
    assert edge(index, "Get", "Find")[0].callee_class == "Repo"
    assert not edge(index, "Find", "Query")                      # database/sql is not scanned code
    assert not [c for c in index.edges() if c.callee in ("WriteFile", "Command")]


def test_net_http_entry_points_and_main():
    assert routes(load("nethttp")) == [("http", "/export", "export"), ("http", "/users/{id}", "getUser"), ("main", "", "main")]


def test_gin_groups_are_joined_into_the_route():
    assert routes(load("gin")) == [("http", "/api/v1/items", "create"), ("http", "/health", "health"), ("main", "", "main")]


def test_echo_groups_are_joined_into_the_route():
    assert routes(load("echo")) == [("http", "/notes", "list"), ("http", "/notes/:id", "remove"), ("main", "", "main")]


@pytest.mark.parametrize("repo, kinds", [("nethttp", {"sql", "file", "command"}), ("gin", {"sql"})])
def test_sinks(repo, kinds):
    assert {s.kind for s in load(repo).sinks} == kinds


def test_broken_go_does_not_raise_and_other_languages_are_unaffected():
    index = build_index({"a.go": "package x\nfunc ((((", "b.py": "def f():\n    pass\n"})
    assert [s.name for s in index.symbols] == ["f"] and index.unsupported == []
