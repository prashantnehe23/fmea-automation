"""B-079 (e): the remediator applies fixes in greedy-marginal order (ADR-037 decision 5 as amended 2026-12-06).

Repeatedly pick the finding whose fix removes the most remaining RPN: its own RPN plus the RPN of the chains it breaks that no
earlier pick has already broken; recompute after each pick. Ties: own RPN, then input order. With no chains the order is the old RPN order.

  AC1  a hub on overlapping chains is counted once after it is fixed
  AC2  a standalone high-RPN finding is not starved by a weak chain
  AC3  the order is deterministic, and without chains it equals the old order
  AC4  each fix says what it removes
  AC5  numbers: the risk removed after the first 1, 3 and 5 fixes under the old rules and the greedy one (see the report)
"""
import pytest

import agents.remediator as remediator
from core import chain_linker
from test_b079d_chain_outputs import chain, fid, fixes, rescan, scenario  # noqa: F401  (helpers and the fix-recording fixture)


def rows_of(spec):
    return [{"id": fid(n), "name": name, "rpn": rpn} for n, (name, rpn) in enumerate(spec, 1)]


HUB = rows_of([("f1", 100), ("hub", 120), ("f3", 200), ("f4", 90), ("f5", 80), ("f6", 60), ("alone", 500)])
HUB_CHAINS = [chain(1, 2, 3, rpn=300), chain(4, 2, 5, rpn=280), chain(3, 6, rpn=100)]


def test_a_hub_on_overlapping_chains_is_counted_once_after_it_is_fixed():
    plan = chain_linker.fix_order([r["rpn"] for r in HUB], [r["id"] for r in HUB], {"chains": HUB_CHAINS})
    names = [HUB[p["index"]]["name"] for p in plan]
    assert names[:3] == ["hub", "alone", "f3"]
    hub = plan[0]
    assert (hub["chains_removed"], hub["chain_rpn_removed"], hub["own_rpn"]) == (2, 580, 120)
    f3 = plan[2]                                                    # chains A (300) is already gone: only C (100) is left to break
    assert (f3["chains_removed"], f3["chain_rpn_removed"]) == (1, 100)
    assert sum(p["chains_removed"] for p in plan) == 3                  # every chain is broken once, by the first finding fixed on it


def test_a_standalone_high_rpn_finding_is_not_starved_by_a_weak_chain():
    rows = rows_of([("a", 50), ("b", 50), ("alone", 500)])
    assert [rows[p["index"]]["name"] for p in chain_linker.fix_order([50, 50, 500], [r["id"] for r in rows], {"chains": [chain(1, 2, rpn=100)]})] == ["alone", "a", "b"]


def test_the_order_is_deterministic_for_ties_and_for_any_chain_order():
    rows = rows_of([("a", 100), ("b", 100), ("c", 100), ("d", 100)])
    ids = [r["id"] for r in rows]
    chains = [chain(1, 2, rpn=50), chain(3, 4, rpn=50)]
    first = chain_linker.fix_order([100] * 4, ids, {"chains": chains})
    assert first == chain_linker.fix_order([100] * 4, ids, {"chains": list(reversed(chains))})
    assert [p["index"] for p in first] == [0, 2, 1, 3]                  # ties: own RPN equal, so input order; the second pick is the other chain


@pytest.mark.parametrize("chains", [None, {}, {"chains": []}])
def test_without_chains_the_order_is_the_old_rpn_order_with_input_order_for_ties(chains):
    rpns = [120, 300, 120, 90, 300]
    got = [p["index"] for p in chain_linker.fix_order(rpns, [fid(i) for i in range(1, 6)], chains)]
    assert got == sorted(range(5), key=lambda i: -rpns[i]) == [1, 4, 0, 2, 3]
    assert all(p["chains_removed"] == 0 and p["chain_rpn_removed"] == 0 for p in chain_linker.fix_order(rpns, [fid(i) for i in range(1, 6)], chains))


def test_a_chain_naming_a_finding_that_is_not_in_the_list_is_ignored():
    got = chain_linker.fix_order([100, 200], [fid(1), fid(2)], {"chains": [chain(1, 9, rpn=500)]})
    assert [p["index"] for p in got] == [0, 1] and got[0]["chain_rpn_removed"] == 500    # a chain through a listed finding still counts for it


def test_each_fix_says_what_it_removes():
    assert chain_linker.fix_reason({"chains_removed": 3, "chain_rpn_removed": 640, "own_rpn": 280}) == "removes 3 chains worth 640 plus its own 280"
    assert chain_linker.fix_reason({"chains_removed": 1, "chain_rpn_removed": 100, "own_rpn": 60}) == "removes 1 chain worth 100 plus its own 60"
    assert chain_linker.fix_reason({"chains_removed": 0, "chain_rpn_removed": 0, "own_rpn": 90}) == "removes its own 90"


# ── in the remediator ────────────────────────────────────────────────────────

def test_the_remediator_applies_fixes_in_greedy_order_and_reports_what_each_removes(fixes, monkeypatch):    # noqa: F811
    rows = [scenario(1, "Alone", 300), scenario(2, "OnChainLow", 100), scenario(3, "OnChainHigh", 120)]
    rescan(monkeypatch, [r for _, _, r in rows])
    out = remediator.apply_and_rescan([f for f, _, _ in rows], [p for _, p, _ in rows], [r for _, _, r in rows], "code", chains={"chains": [chain(2, 3, rpn=200)]})
    assert fixes == ["OnChainHigh", "Alone", "OnChainLow"]                  # 320 first; then Alone 300 beats the leftover member (100)
    by = {r.failure_mode: r for r in out}
    assert by["OnChainHigh"].fix_reason == "removes 1 chain worth 200 plus its own 120" and by["OnChainHigh"].fix_order == 1
    assert by["Alone"].fix_reason == "removes its own 300" and by["Alone"].fix_order == 2
    assert by["OnChainLow"].fix_reason == "removes its own 100" and by["OnChainLow"].fix_order == 3
    assert [r.failure_mode for r in out] == ["Alone", "OnChainLow", "OnChainHigh"]          # results stay in the findings' order


def test_without_chains_the_remediator_order_is_the_old_one(fixes, monkeypatch):                          # noqa: F811
    rows = [scenario(1, "Alone", 300), scenario(2, "OnChainLow", 100), scenario(3, "OnChainHigh", 120)]
    rescan(monkeypatch, [r for _, _, r in rows])
    out = remediator.apply_and_rescan([f for f, _, _ in rows], [p for _, p, _ in rows], [r for _, _, r in rows], "code")
    assert fixes == ["Alone", "OnChainHigh", "OnChainLow"] and [r.fix_reason for r in out] == ["removes its own 300", "removes its own 100", "removes its own 120"]


# ── numbers: risk removed after the first 1, 3 and 5 fixes ───────────────────

def removed_after(order_indexes, own, chains, ids, k):
    done = [ids[i] for i in order_indexes[:k]]
    broken = [c for c in chains if set(c["findings"]) & set(done)]
    return sum(own[i] for i in order_indexes[:k]) + sum(c["rpn"] for c in broken)


def by_static_chain_sum(own, ids, chains):                      # (a) the first rule: chain weight (sum), then own RPN
    w = chain_linker.chain_weights({"chains": chains})
    return sorted(range(len(own)), key=lambda i: (-w.get(ids[i], 0), -own[i]))


def by_additive(own, ids, chains):                              # (c) own RPN + chain weight, computed once
    w = chain_linker.chain_weights({"chains": chains})
    return sorted(range(len(own)), key=lambda i: -(own[i] + w.get(ids[i], 0)))


def by_greedy(own, ids, chains):
    return [p["index"] for p in chain_linker.fix_order(own, ids, {"chains": chains})]


def scenarios():
    import chain_fixtures as cf
    out = {}
    for name, fx in cf.FIXTURES.items():
        res, _ = chain_linker.link(fx["nodes"], fx["files"], lambda p, m, fx=fx: fx["answer"])
        own = [n["severity"] * n["occurrence"] * n["detectability"] for n in fx["nodes"]]
        out[name] = (own, [n["id"] for n in fx["nodes"]], res["chains"])
    out["hub (added)"] = ([r["rpn"] for r in HUB], [r["id"] for r in HUB], [dict(c) for c in HUB_CHAINS])
    return out


def test_greedy_never_removes_less_than_the_other_rules_after_the_first_pick_and_wins_on_overlap():
    table = {}
    for name, (own, ids, chains) in scenarios().items():
        for k in (1, 2, 3, 5):
            kk = min(k, len(own))
            row = {label: removed_after(fn(own, ids, chains), own, chains, ids, kk) for label, fn in
                   (("a", by_static_chain_sum), ("c", by_additive), ("d", by_greedy))}
            table[(name, k)] = row
            assert row["d"] >= row["c"] and row["d"] >= row["a"], (name, k, row)         # greedy is optimal for one pick and never behind here
    assert table[("hub (added)", 3)]["d"] > table[("hub (added)", 3)]["a"]
    print(table)


def test_greedy_matches_the_best_order_for_one_pick_by_brute_force():
    for name, (own, ids, chains) in scenarios().items():
        best = max(removed_after([i], own, chains, ids, 1) for i in range(len(own)))
        assert removed_after(by_greedy(own, ids, chains), own, chains, ids, 1) == best, name
