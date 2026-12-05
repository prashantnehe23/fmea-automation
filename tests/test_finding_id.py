"""B-061 (ADR-041) — the stable finding id: the pure functions (T1)."""

import re

from core.findings import ensure_finding_ids, finding_id_for, finding_identity, finding_uri_token


def test_id_is_deterministic_url_safe_and_project_scoped():
    a = finding_id_for(1, "abc")
    assert a == finding_id_for(1, "abc")
    assert re.fullmatch(r"f_[0-9a-f]{16}", a)
    assert finding_id_for(2, "abc") != a                     # the same quote in another project is another finding


def test_a_taken_id_gets_a_numeric_suffix_in_the_seed():
    first = finding_id_for(1, "same name")
    second = finding_id_for(1, "same name", taken={first})
    third = finding_id_for(1, "same name", taken={first, second})
    assert len({first, second, third}) == 3


def test_uri_token_is_the_id_and_rejects_anything_else():
    fid = finding_id_for(1, "x")
    assert finding_uri_token(fid) == fid
    for bad in ("", "SQL injection", "f_zz", "../etc", None):
        try:
            finding_uri_token(bad)
        except ValueError:
            continue
        raise AssertionError(f"{bad!r} was accepted")


def _scan(names, evidence=None):
    failures = [{"failure_mode": n, "evidence": (evidence or {}).get(i)} for i, n in enumerate(names)]
    return {"failures": failures,
            "controls": [{"failure_mode": n} for n in names], "risks": [{"failure_mode": n} for n in names],
            "root_causes": [{"failure_mode": n} for n in names], "remediations": [{"failure_mode": n} for n in names],
            "validations": [{"failure_mode": n} for n in names],
            "scenario_linkage": {"explanations": [{"failure_mode": n} for n in names]}}


def test_old_scan_gets_ids_on_every_failure_and_child_deterministically():
    one = ensure_finding_ids(1, _scan(["A", "B"]), [])
    two = ensure_finding_ids(1, _scan(["A", "B"]), [])
    ids = [f["finding_id"] for f in one["failures"]]
    assert len(set(ids)) == 2 and ids == [f["finding_id"] for f in two["failures"]]
    for key in ("controls", "risks", "root_causes", "remediations", "validations"):
        assert [c["finding_id"] for c in one[key]] == ids
    assert [c["finding_id"] for c in one["scenario_linkage"]["explanations"]] == ids


def test_two_findings_with_one_name_get_two_ids_and_their_own_children():
    scan = _scan(["Dup", "Dup"])
    scan["controls"][0]["gaps"], scan["controls"][1]["gaps"] = ["first"], ["second"]
    out = ensure_finding_ids(1, scan, [])
    a, b = (f["finding_id"] for f in out["failures"])
    assert a != b
    assert [(c["finding_id"], c["gaps"]) for c in out["controls"]] == [(a, ["first"]), (b, ["second"])]


def test_registry_row_id_is_reused_by_identity_then_by_name():
    quote = "a.py:1 `os.system('ping ' + request.args['host'])`"
    rows = [{"finding_id": "f_1111111111111111", "failure_mode": "Old name", "identity_key": finding_identity(quote)},
            {"finding_id": "f_2222222222222222", "failure_mode": "By name", "identity_key": None}]
    out = ensure_finding_ids(1, _scan(["Renamed", "By name"], {0: quote}), rows)
    assert [f["finding_id"] for f in out["failures"]] == ["f_1111111111111111", "f_2222222222222222"]


def test_children_are_matched_by_name_when_the_lists_differ_in_length():
    scan = _scan(["A", "B"])
    scan["controls"] = scan["controls"][1:]               # the first finding has no assessment
    out = ensure_finding_ids(1, scan, [])
    assert [c["finding_id"] for c in out["controls"]] == [out["failures"][1]["finding_id"]]


def test_existing_ids_are_kept():
    scan = _scan(["A"])
    scan["failures"][0]["finding_id"] = "f_aaaaaaaaaaaaaaaa"
    assert ensure_finding_ids(1, scan, [])["failures"][0]["finding_id"] == "f_aaaaaaaaaaaaaaaa"
