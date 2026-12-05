"""
B-080 phase 1 — deterministic crypto inventory (ADR-038).

  AC  inventory is correct on two fixture repos, with file:line
  AC  a rescan after a simulated algorithm change raises a drift finding
  AC  the standards table is versioned ontology data and findings cite it
  AC  the scan makes no model call and no network call
  (CBOM export: test_cbom.py; the PR-check gate: test_pr_check.py)
"""
import ast
import copy
import json
import socket
from pathlib import Path

import pytest

from core import crypto_scan, ontology

FIX = Path(__file__).parent / "fixtures" / "crypto"


def load(repo: str) -> dict[str, str]:
    root = FIX / repo
    return {str(p.relative_to(root)): p.read_text(encoding="utf-8") for p in sorted(root.rglob("*")) if p.is_file()}


def code_assets(inv):
    return {(a["file"], l, a["algorithm"], a["purpose"]) for a in inv["assets"] if a["source"] == "code" for l in a["lines"]}


def libraries(inv):
    return {(a["file"], a["line"], a["library"]) for a in inv["assets"] if a["source"] == "dependency"}


def findings(inv):
    return {(f["kind"], f["file"], f["line"]) for f in inv["findings"]}


# --- inventory ---------------------------------------------------------------

def test_inventory_of_the_python_and_java_fixture_repo_has_exact_places():
    inv = crypto_scan.scan(load("repo_a"))
    assert code_assets(inv) == {
        ("app/auth.py", 9, "md5", "hash"), ("app/auth.py", 17, "sha_2", "hash"), ("app/auth.py", 21, "rsa", "key-material"),
        ("app/auth.py", 29, "aes_ecb", "encryption"), ("src/Crypto.java", 7, "sha_1", "hash"), ("src/Crypto.java", 11, "rsa", "encryption")}
    assert libraries(inv) == {("requirements.txt", 1, "cryptography"), ("requirements.txt", 3, "pycrypto"),
                              ("pom.xml", 5, "org.bouncycastle:bcprov-jdk18on")}       # requests and junit are not crypto libraries
    assert findings(inv) == {
        ("deprecated-primitive", "app/auth.py", 9), ("weak-kdf", "app/auth.py", 9), ("rng-misuse", "app/auth.py", 13),
        ("tls-misconfig", "app/auth.py", 25), ("deprecated-primitive", "app/auth.py", 29), ("hardcoded-key", "app/auth.py", 29),
        ("deprecated-primitive", "src/Crypto.java", 7), ("deprecated-primitive", "src/Crypto.java", 11), ("rng-misuse", "src/Crypto.java", 16)}


def test_inventory_of_the_typescript_csharp_go_fixture_repo_has_exact_places():
    inv = crypto_scan.scan(load("repo_b"))
    assert code_assets(inv) == {
        ("web/token.ts", 5, "sha_1", "hash"), ("web/token.ts", 15, "aes_gcm", "encryption"), ("svc/Keys.cs", 7, "sha_1", "hash"),
        ("svc/Keys.cs", 12, "pbkdf2", "kdf"), ("svc/Keys.cs", 17, "rsa", "key-material")}
    assert libraries(inv) == {("package.json", 4, "crypto-js"), ("package.json", 8, "jose"), ("go.mod", 6, "golang.org/x/crypto"),
                              ("svc/App.csproj", 3, "bouncycastle.cryptography")}
    assert findings(inv) == {("deprecated-primitive", "web/token.ts", 5), ("rng-misuse", "web/token.ts", 9), ("tls-misconfig", "web/token.ts", 12),
                             ("deprecated-primitive", "svc/Keys.cs", 7), ("weak-kdf", "svc/Keys.cs", 12)}


def test_the_scan_is_deterministic_and_independent_of_file_order():
    files = load("repo_a")
    reordered = dict(reversed(list(files.items())))
    assert json.dumps(crypto_scan.scan(files), sort_keys=True) == json.dumps(crypto_scan.scan(reordered), sort_keys=True)


@pytest.mark.parametrize("source,expected", [
    ("import secrets\ndef make_token():\n    return secrets.token_hex(16)\n", set()),                                   # a CSPRNG is fine
    ("import random\ndef pick_color():\n    return random.choice(['a', 'b'])\n", set()),                               # not a security value
    ("import hashlib\ndef f(d):\n    return hashlib.sha256(d).digest()\n", set()),                                    # approved hash: inventory, no finding
    ("# hashlib.md5(x) was removed\ndef f():\n    return 1\n", set()),                                                 # comment
    ("def f():\n    return 'md5'\n", set()),                                                                          # a string, not a call
    ("import hashlib\ndef f(pw, salt):\n    return hashlib.pbkdf2_hmac('sha256', pw, salt, 600000)\n", set()),         # enough iterations
])
def test_clean_code_raises_no_finding(source, expected):
    inv = crypto_scan.scan({"a.py": source})
    assert {(f["kind"], f["line"]) for f in inv["findings"]} == expected


def test_a_key_literal_is_reported_by_place_and_its_bytes_never_reach_the_result():
    inv = crypto_scan.scan({"a.py": 'from Crypto.Cipher import AES\ndef f():\n    return AES.new(b"s3cretKEYbytes!!", AES.MODE_GCM)\n'})
    assert ("hardcoded-key", 3) in {(f["kind"], f["line"]) for f in inv["findings"]}
    assert "s3cretKEYbytes" not in json.dumps(inv)


def test_keys_found_by_the_secret_scanner_become_hardcoded_key_findings():
    secrets = [{"path": "k.pem", "line": 1, "kind": "private-key", "name": ""},
               {"path": "c.py", "line": 4, "kind": "hardcoded-secret", "name": "signing_key"},
               {"path": "c.py", "line": 5, "kind": "hardcoded-secret", "name": "api_key"}]          # an API token is not a crypto key
    inv = crypto_scan.scan({}, secrets=secrets)
    assert findings(inv) == {("hardcoded-key", "k.pem", 1), ("hardcoded-key", "c.py", 4)}


def test_an_unreadable_manifest_is_listed_not_guessed():
    inv = crypto_scan.scan({"package.json": "{not json", "pom.xml": "<!DOCTYPE x [<!ENTITY a 'b'>]><project/>"})
    assert inv["unreadable_manifests"] == ["package.json", "pom.xml"] and inv["assets"] == []


# --- drift -------------------------------------------------------------------

def test_a_rescan_after_an_algorithm_change_raises_a_drift_finding():
    files = load("repo_a")
    before = crypto_scan.scan(files)
    assert before["drift"] == []                                                 # a first scan has no baseline
    changed = dict(files, **{"app/auth.py": files["app/auth.py"].replace("AES.MODE_ECB", "AES.MODE_GCM")})
    after = crypto_scan.scan(changed, previous=before)
    assert [(d["change"], d["file"], d["line"], d["algorithm"], d["previous_algorithm"]) for d in after["drift"]] \
        == [("algorithm_changed", "app/auth.py", 29, "aes_gcm", "aes_ecb")]


def test_drift_reports_a_new_deprecated_use_a_new_library_and_a_removal():
    files = load("repo_a")
    before = crypto_scan.scan(files)
    files = dict(files)
    files["app/extra.py"] = "import hashlib\ndef etag(d):\n    return hashlib.sha1(d).hexdigest()\n"
    files["requirements.txt"] = "cryptography==42.0.0\nrequests==2.32.0\nlibsodium==1.0\n"        # pycrypto removed
    del files["src/Crypto.java"]
    drift = {(d["change"], d["file"], d["algorithm"]) for d in crypto_scan.scan(files, previous=before)["drift"]}
    assert drift == {("deprecated_appeared", "app/extra.py", "sha_1"), ("removed", "src/Crypto.java", "sha_1"),
                     ("removed", "src/Crypto.java", "rsa"), ("removed", "requirements.txt", None)}


def test_moving_code_within_a_file_is_not_drift():
    files = load("repo_a")
    before = crypto_scan.scan(files)
    shifted = dict(files, **{"app/auth.py": "\n\n" + files["app/auth.py"]})
    assert crypto_scan.scan(shifted, previous=before)["drift"] == []


# --- standards table ---------------------------------------------------------

def test_every_algorithm_and_finding_cites_a_standard_the_ontology_defines():
    vocab = ontology.load_vocab()
    standards = vocab["crypto_standards"]["standards"]
    for needed in ("FIPS 203", "FIPS 204", "FIPS 205", "RFC 9180", "NIST IR 8547", "CNSA 2.0"):
        assert needed in standards
    allowed = set(vocab["vocabularies"]["standard_status"]["values"])
    for name, spec in vocab["crypto_standards"]["algorithms"].items():
        assert set(spec["cites"]) <= set(standards), name
        assert {spec["status"], *spec.get("purpose_status", {}).values()} <= allowed, name
    for inv in (crypto_scan.scan(load("repo_a")), crypto_scan.scan(load("repo_b"))):
        for f in inv["findings"]:
            if f["kind"] == "deprecated-primitive":
                assert f["cites"] and set(f["cites"]) <= set(standards) and f["status"] == "deprecated"


def test_rsa_is_deprecated_for_new_encryption_but_legacy_classical_for_other_uses():
    inv = crypto_scan.scan(load("repo_a"))
    rsa = {a["purpose"]: a["status"] for a in inv["assets"] if a["algorithm"] == "rsa"}
    assert rsa == {"encryption": "deprecated", "key-material": "legacy-classical"}


def test_changing_the_standards_table_changes_the_vocabulary_digest():
    vocab = ontology.load_vocab()
    edited = copy.deepcopy(vocab)
    edited["crypto_standards"]["algorithms"]["md5"]["status"] = "legacy-classical"
    assert ontology.vocab_digest(edited) != ontology.vocab_digest(vocab)
    assert crypto_scan.scan({"a.py": "import hashlib\ndef f(d):\n    return hashlib.md5(d)\n"}, vocab=edited)["findings"] == []


# --- ontology instances ------------------------------------------------------

def test_the_inventory_is_valid_fmea_triples_with_file_and_line_and_serializes_deterministically():
    inv = crypto_scan.scan(load("repo_a"))
    triples = crypto_scan.to_triples(inv)
    ontology.validate(triples)
    turtle = ontology.to_turtle(triples)
    assert turtle == ontology.to_turtle(list(reversed(triples)))
    assert 'fmea:file "src/Crypto.java"' in turtle and "fmea:line 11" in turtle and "fmea:algorithm-sha_1" in turtle
    assert 'fmea:cites "NIST IR 8547"' in turtle and 'fmea:standardStatus "deprecated"' in turtle


# --- phase 1 is deterministic: no model, no network --------------------------

def test_the_scanner_imports_no_model_or_network_code():
    banned = {"openai", "httpx", "requests", "urllib", "socket", "agents", "core.llm", "core.providers", "core.github_fetcher"}
    for module in ("core/crypto_scan.py", "core/cbom.py"):
        tree = ast.parse((Path(__file__).parent.parent / module).read_text(encoding="utf-8"))
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert not {n for n in names if any(n == b or n.startswith(b + ".") for b in banned)}, module


def test_scanning_works_with_the_network_closed(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("network used")
    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    assert crypto_scan.scan(load("repo_b"))["assets"]


# --- the pipeline stage ------------------------------------------------------

def test_the_pipeline_stage_splits_the_scanned_code_and_never_raises(monkeypatch):
    from core.github_fetcher import file_block
    files = load("repo_a")
    code = "\n\n".join(file_block(p, t) for p, t in files.items())
    inv = crypto_scan.scan_for_pipeline(code, None, None, False)
    assert ("app/auth.py", 9, "md5", "hash") in code_assets(inv)
    monkeypatch.setattr(crypto_scan, "scan", lambda *a, **k: 1 / 0)
    assert "error" in crypto_scan.scan_for_pipeline(code, None, None, False)


def test_a_real_pipeline_run_stores_the_inventory_and_the_next_scan_reports_drift(monkeypatch, tmp_path):
    """The stage is wired into run_fmea, runs without a model, and compares with the project's last stored snapshot."""
    import memory.db as db
    from api.schemas import serialize_result
    from core.github_fetcher import file_block
    from test_finding_lifecycle import Harness, failure
    h = Harness(monkeypatch, tmp_path)
    v1 = file_block("app/crypto.py", "import hashlib\n\n\ndef tag(d):\n    return hashlib.md5(d).hexdigest()\n")
    first = h.scan([failure("Something")], code=v1)
    assert [(a["algorithm"], a["line"]) for a in first["crypto_inventory"]["assets"]] == [("md5", 5)]
    assert first["crypto_inventory"]["drift"] == []
    db.save_scan_snapshot(first["workspace_id"], first["db_scan_id"], first["fingerprint"], serialize_result(first), {})
    second = h.scan([failure("Something")], code=v1.replace("md5", "sha256"))
    assert [(d["change"], d["previous_algorithm"], d["algorithm"]) for d in second["crypto_inventory"]["drift"]] == [("algorithm_changed", "md5", "sha_2")]
