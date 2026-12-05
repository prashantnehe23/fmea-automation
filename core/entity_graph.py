"""core/entity_graph.py — B-088 (ADR-040 decision 6): component edges with a degree cap.

Edges between source files come from the code index's resolved cross-file calls (core/component_map). A ubiquitous
component (an auth middleware every handler calls) would otherwise dominate every path through the graph, so each node
keeps at most `cap` edges, in and out. Edges are taken heaviest first (ties by URI); an edge is dropped when either end is
full, and every drop is logged. Deterministic.
"""
from __future__ import annotations

from collections import Counter

DEFAULT_CAP = 25


def cap_edges(edges: Counter | dict, cap: int = DEFAULT_CAP) -> tuple[list[tuple[str, str, int]], list[dict]]:
    """([(from, to, weight)] kept, [{"node", "dropped"}] per node that lost edges). `edges` maps (from, to) to a weight."""
    kept, degree, dropped = [], Counter(), Counter()
    for (a, b), weight in sorted(edges.items(), key=lambda item: (-item[1], item[0])):
        if degree[a] >= cap or degree[b] >= cap:
            for node in (a, b):
                if degree[node] >= cap:
                    dropped[node] += 1
            continue
        kept.append((a, b, weight))
        degree[a] += 1
        degree[b] += 1
    return sorted(kept), [{"node": n, "dropped": c, "reason": "degree_capped"} for n, c in sorted(dropped.items())]
