"""
B-080 phase 2b — agility policy (API only), post-quantum migration stubs, CBOM per release (ADR-038).

  AC  a project policy is validated, stored, shown, and enforced on every scan
  AC  stubs are deterministic and fail until filled in
  AC  a release CBOM is a named, immutable freeze of the latest stored inventory, schema-valid, with OSV results in `vulnerabilities`
"""
import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

import memory.db as db
from core import crypto_policy, crypto_scan, crypto_stubs
from core.workspace import WorkspaceContext
from test_cbom import validator
from test_crypto_scan import load

REPO = load("repo_a")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "fmea.db")
    from api.main import app
    return TestClient(app)


def project(client, name="api"):
    portfolio = client.post("/api/portfolios", json={"name": "Shop"}).json()
    return client.post(f"/api/portfolios/{portfolio['id']}/projects", json={"name": name}).json()


def stored_scan(project_id, inventory):
    """A stored scan snapshot for the project, as the scan route leaves it."""
    workspace_id = db.upsert_workspace(WorkspaceContext(customer="Shop", project="api", function="", business_tier="Tier 1",
                                                        user_type="u", business_context=""))
    return db.save_scan_snapshot(workspace_id, None, f"fp-{len(json.dumps(inventory))}", {"crypto_inventory": inventory}, {})


# --- policy -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("policy", [{"allowed_algorithms": []}, {"allowed_algorithms": ["rot13"]}, {"allowed_algorithms": "aes_gcm"},
                                    {"other": 1}, {"require_pq_for_new_data": "yes"}, "text", ["a"]])
def test_a_bad_policy_is_refused_with_a_plain_message(policy):
    with pytest.raises(ValueError):
        crypto_policy.validate(policy)


def test_a_good_policy_is_cleaned_and_none_or_empty_means_no_policy():
    assert crypto_policy.validate({"allowed_algorithms": ["sha_2", "aes_gcm", "sha_2"]}) == {"allowed_algorithms": ["aes_gcm", "sha_2"], "require_pq_for_new_data": False}
    assert crypto_policy.validate(None) is None and crypto_policy.validate({}) is None


def test_the_policy_is_set_shown_and_cleared_per_project_through_the_api(client):
    one, two = project(client, "one"), project(client, "two")
    ok = client.patch(f"/api/projects/{one['id']}", json={"crypto_policy": {"allowed_algorithms": ["aes_gcm"], "require_pq_for_new_data": True}})
    assert ok.status_code == 200
    shown = {p["id"]: p["crypto_policy"] for po in client.get("/api/portfolios").json() for p in po["projects"]}
    assert shown[one["id"]] == {"allowed_algorithms": ["aes_gcm"], "require_pq_for_new_data": True} and shown[two["id"]] is None
    bad = client.patch(f"/api/projects/{one['id']}", json={"crypto_policy": {"allowed_algorithms": ["rot13"]}})
    assert bad.status_code == 422 and "rot13" in bad.json()["detail"]
    assert client.patch(f"/api/projects/{one['id']}", json={"crypto_policy": None}).status_code == 200
    assert next(p for po in client.get("/api/portfolios").json() for p in po["projects"] if p["id"] == one["id"])["crypto_policy"] is None


def test_an_algorithm_outside_the_allowed_list_is_a_policy_violation_with_its_place():
    inv = crypto_scan.scan(REPO, policy={"allowed_algorithms": ["sha_2", "aes_gcm"], "require_pq_for_new_data": False})
    violations = {(f["file"], f["line"], f["algorithm"]) for f in inv["findings"] if f["kind"] == "policy-violation"}
    assert violations == {("app/auth.py", 9, "md5"), ("app/auth.py", 21, "rsa"), ("app/auth.py", 29, "aes_ecb"),
                          ("src/Crypto.java", 7, "sha_1"), ("src/Crypto.java", 11, "rsa")}
    assert crypto_scan.scan(REPO, policy={"allowed_algorithms": None, "require_pq_for_new_data": False})["findings"] == crypto_scan.scan(REPO)["findings"]


def test_new_quantum_vulnerable_use_violates_a_post_quantum_requirement_but_existing_use_and_pqc_do_not():
    policy = {"allowed_algorithms": None, "require_pq_for_new_data": True}
    before = crypto_scan.scan(REPO)
    assert not [f for f in crypto_scan.scan(REPO, policy=policy)["findings"] if f["kind"] == "policy-violation"]      # first scan: no baseline
    more = dict(REPO, **{"app/new.py": "from cryptography.hazmat.primitives.asymmetric import rsa\ndef seal(k, d):\n    return rsa.encrypt(d, k)\n",
                         "app/pq.py": "import oqs\ndef kem():\n    return oqs.KeyEncapsulation('ML-KEM-768')\n"})
    after = crypto_scan.scan(more, previous=before, policy=policy)
    violations = [f for f in after["findings"] if f["kind"] == "policy-violation"]
    assert [(f["file"], f["algorithm"]) for f in violations] == [("app/new.py", "rsa")]          # the old RSA and the new ML-KEM are fine
    assert "requires post-quantum" in violations[0]["title"]


def test_a_scan_reads_the_projects_stored_policy(client):
    created = project(client)
    workspace_id = db.upsert_workspace(WorkspaceContext(customer="Shop", project="api", function="", business_tier="Tier 1", user_type="u", business_context=""))
    client.patch(f"/api/projects/{created['id']}", json={"crypto_policy": {"allowed_algorithms": ["sha_2"]}})
    from core.github_fetcher import file_block
    code = "\n\n".join(file_block(p, t) for p, t in REPO.items())
    inventory = crypto_scan.scan_for_pipeline(code, None, workspace_id, False)
    assert any(f["kind"] == "policy-violation" and f["algorithm"] == "md5" for f in inventory["findings"])
    assert inventory["policy"]["allowed_algorithms"] == ["sha_2"]


# --- stubs ---------------------------------------------------------------------------------------------------------

def test_stubs_exist_for_each_quantum_vulnerable_use_in_the_language_of_its_file_and_are_deterministic():
    inv = crypto_scan.scan(load("repo_a"))
    stubs = crypto_stubs.stubs_for(inv)
    assert [(s["file"], s["algorithm"], s["language"], s["framework"]) for s in stubs] == [
        ("app/auth.py", "rsa", "python", "pytest"), ("src/Crypto.java", "rsa", "java", "JUnit 5")]
    assert stubs == crypto_stubs.stubs_for(crypto_scan.scan(load("repo_a")))
    for s in stubs:
        assert set(s["stubs"]) == {"kat", "interop", "downgrade", "fuzz"} and "ML-KEM" in s["target"]
    assert not crypto_stubs.stubs_for(crypto_scan.scan({"a.py": "import hashlib\ndef f(d):\n    return hashlib.sha256(d).digest()\n"}))   # nothing to migrate
    csharp = crypto_stubs.stubs_for(crypto_scan.scan(load("repo_b")))
    assert [s["language"] for s in csharp] == ["csharp"]


def test_no_stub_contains_a_test_vector_or_key_material():
    import re
    for repo in ("repo_a", "repo_b"):
        for s in crypto_stubs.stubs_for(crypto_scan.scan(load(repo))):
            for stub in s["stubs"].values():
                assert not re.search(r"\b[0-9a-fA-F]{32,}\b", stub["code"]) and "BEGIN" not in stub["code"]


def test_every_python_stub_fails_when_run_so_it_cannot_pass_as_evidence(tmp_path):
    for s in crypto_stubs.stubs_for(crypto_scan.scan(REPO)):
        if s["language"] != "python":
            continue
        for kind, stub in s["stubs"].items():
            path = tmp_path / f"test_{kind}.py"
            path.write_text(stub["code"], encoding="utf-8")
            run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(path)], capture_output=True, text=True, cwd=tmp_path)
            assert run.returncode == 1 and "not implemented" in run.stdout, kind


def test_the_other_languages_stubs_fail_by_construction():
    marks = {"java": "fail(\"not implemented", "csharp": "Assert.Fail(\"not implemented", "typescript": "throw new Error('not implemented"}
    samples = {"java": load("repo_a")["src/Crypto.java"], "csharp": load("repo_b")["svc/Keys.cs"],
               "typescript": 'import crypto from "crypto";\nexport function f(){ return crypto.generateKeyPairSync("rsa", {modulusLength: 2048}); }\n'}
    for language, text in samples.items():
        path = {"java": "A.java", "csharp": "A.cs", "typescript": "a.ts"}[language]
        stubs = crypto_stubs.stubs_for(crypto_scan.scan({path: text}))
        assert stubs and all(marks[language] in stub["code"] for s in stubs for stub in s["stubs"].values()), language


def test_the_stubs_route_serves_the_latest_stored_inventory(client):
    created = project(client)
    assert client.get(f"/api/projects/{created['id']}/crypto/stubs").status_code == 409       # nothing scanned yet
    assert client.get("/api/projects/9999/crypto/stubs").status_code == 404
    inv = crypto_scan.scan(REPO)
    inv["stubs"] = crypto_stubs.stubs_for(inv)
    stored_scan(created["id"], inv)
    body = client.get(f"/api/projects/{created['id']}/crypto/stubs").json()
    assert [s["file"] for s in body["stubs"]] == ["app/auth.py", "src/Crypto.java"]


# --- CBOM per release -------------------------------------------------------------------------------------------

def inventory_with_enrichment():
    inv = crypto_scan.scan(REPO)
    lib = next(a for a in inv["assets"] if a["library"] == "cryptography")
    inv["enrichment"] = {"status": "ok", "advisories": [{"asset": lib["id"], "library": "cryptography", "version": "42.0.0", "ids": ["GHSA-aaaa-bbbb-cccc"]}]}
    first = next(a for a in inv["assets"] if a["algorithm"] == "md5")
    from core import ontology
    inv["context"] = {"status": "ok", "triples": [[ontology.entity_uri("CryptoAsset", first["id"]), "dataLifetime", "long"]]}
    return inv


def test_a_release_freezes_the_latest_stored_inventory_as_a_valid_cyclonedx_document(client):
    created = project(client)
    assert client.post(f"/api/projects/{created['id']}/cbom-releases", json={"label": "v1.0"}).status_code == 409    # nothing stored
    stored_scan(created["id"], inventory_with_enrichment())
    assert client.post(f"/api/projects/{created['id']}/cbom-releases", json={"label": "v1.0"}).status_code == 201
    assert [r["label"] for r in client.get(f"/api/projects/{created['id']}/cbom-releases").json()] == ["v1.0"]
    doc = client.get(f"/api/projects/{created['id']}/cbom-releases/v1.0").json()
    validator().validate(doc)
    assert doc["metadata"]["component"]["version"] == "v1.0" and doc["metadata"]["component"]["name"] == "api"
    assert doc["vulnerabilities"][0]["id"] == "GHSA-aaaa-bbbb-cccc" and doc["vulnerabilities"][0]["affects"][0]["ref"].startswith("fmea:cryptoasset-")
    md5 = next(c for c in doc["components"] if c["bom-ref"] == "fmea:algorithm-md5")
    assert "dataLifetime=long" in md5["evidence"]["occurrences"][0]["additionalContext"]


def test_a_release_never_changes_and_its_label_cannot_be_reused(client):
    created = project(client)
    stored_scan(created["id"], inventory_with_enrichment())
    client.post(f"/api/projects/{created['id']}/cbom-releases", json={"label": "v1"})
    frozen = client.get(f"/api/projects/{created['id']}/cbom-releases/v1").json()
    stored_scan(created["id"], crypto_scan.scan({"a.py": "import hashlib\ndef f(d):\n    return hashlib.sha256(d).digest()\n"}))     # a later scan
    assert client.get(f"/api/projects/{created['id']}/cbom-releases/v1").json() == frozen
    again = client.post(f"/api/projects/{created['id']}/cbom-releases", json={"label": "v1"})
    assert again.status_code == 409 and "never changed" in again.json()["detail"]
    for method in ("put", "patch", "delete"):
        assert getattr(client, method)(f"/api/projects/{created['id']}/cbom-releases/v1").status_code in (404, 405)
    assert client.get(f"/api/projects/{created['id']}/cbom-releases/none").status_code == 404


@pytest.mark.parametrize("label", ["", " ", "../x", "a b", "x" * 65, "-lead", "v1/2"])
def test_a_bad_label_is_refused(client, label):
    created = project(client)
    stored_scan(created["id"], crypto_scan.scan(REPO))
    assert client.post(f"/api/projects/{created['id']}/cbom-releases", json={"label": label}).status_code == 422


def test_only_security_roles_create_releases_and_every_role_may_read_them():
    from api.policy import POLICY, ROLE_PERMISSIONS
    assert POLICY[("POST", "/api/projects/{project_id}/cbom-releases")] == "ci_config"
    assert "ci_config" not in ROLE_PERMISSIONS["developer"] and "ci_config" in ROLE_PERMISSIONS["security_engineer"]
    assert POLICY[("GET", "/api/projects/{project_id}/cbom-releases/{label}")] == "read"


def test_the_routes_work_on_a_scan_the_job_system_finished_and_not_on_a_partial_one(client):
    """B-060: scans are jobs; a finished job's result is stored as the project's snapshot by finish_scan_result, which is what
    the stubs and release routes read. A scan the spend ceiling stopped is never stored."""
    from api.store import finish_scan_result
    created = project(client)
    workspace_id = db.upsert_workspace(WorkspaceContext(customer="Shop", project="api", function="", business_tier="Tier 1", user_type="u", business_context=""))
    inventory = crypto_scan.scan(REPO)
    inventory["stubs"] = crypto_stubs.stubs_for(inventory)
    partial = {"workspace_id": workspace_id, "fingerprint": "fp-partial", "budget_reached": True, "crypto_inventory": inventory}
    finish_scan_result(partial, "code")
    assert client.get(f"/api/projects/{created['id']}/crypto/stubs").status_code == 409          # nothing stored from a partial scan
    done = {"workspace_id": workspace_id, "fingerprint": "fp-done", "crypto_inventory": inventory}
    finish_scan_result(done, "code")
    assert len(client.get(f"/api/projects/{created['id']}/crypto/stubs").json()["stubs"]) == 2
    assert client.post(f"/api/projects/{created['id']}/cbom-releases", json={"label": "from-job"}).status_code == 201


# --- who may set the policy (engineer's decision, 2026-12-05) -----------------------------------------------------

from test_auth import _user, admin, app  # noqa: E402,F401  (fixtures: real sign-in and roles)


def test_only_security_roles_may_set_a_crypto_policy_and_other_project_fields_keep_their_permission(app, admin):
    created = admin.post("/api/portfolios", json={"name": "Shop"}).json()
    one = admin.post(f"/api/portfolios/{created['id']}/projects", json={"name": "api"}).json()
    url = f"/api/projects/{one['id']}"
    policy = {"crypto_policy": {"allowed_algorithms": ["aes_gcm"]}}
    from membership import grant
    risk = _user(admin, "rita", "risk_manager")
    dana, sam = _user(admin, "dana", "developer"), _user(admin, "sam", "security_engineer")
    for name in ("rita", "dana", "sam"):
        grant(admin, one["id"], name)
    denied = risk.patch(url, json=policy)
    assert denied.status_code == 403 and "security engineer" in denied.json()["detail"]
    assert risk.patch(url, json={"business_tier": "Tier 2"}).status_code == 200            # the other fields: unchanged
    assert dana.patch(url, json=policy).status_code == 403
    assert sam.patch(url, json=policy).status_code == 200
    assert admin.patch(url, json={"crypto_policy": None}).status_code == 200                # clearing needs it too, and admin has it
    assert risk.patch(url, json={"crypto_policy": None}).status_code == 403
