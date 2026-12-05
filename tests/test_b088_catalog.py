"""
B-088 — identity and catalog layer (ADR-040): gated URIs, customer inventory import, resolve(), degree cap.

  AC  every entity carries a type and a catalog-gated URI
  AC  two fixture inventory formats ingest; unmapped entries are rejected and logged, never created
  AC  resolve() maps a fixture runtime event to the correct code-location URI
  AC  a ubiquitous component does not dominate the graph (degree cap)
"""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import memory.db as db
from core import entity_graph, inventory_import, ontology
from core.catalog import Catalog

FIX = Path(__file__).parent / "fixtures" / "catalog"
CSV, JSON = (FIX / "inventory.csv").read_text(encoding="utf-8"), (FIX / "inventory.json").read_text(encoding="utf-8")
CODE = {"src/payments/charge.py": "def charge(amount):\n    return db_write(amount)\n\n\ndef db_write(x):\n    return x\n",
        "src/app.py": "from src.payments.charge import charge\n\n\ndef main():\n    return charge(1)\n",
        "jobs/cleanup.py": "def cleanup():\n    return 1\n"}
FINDINGS = [{"finding_id": "f_" + "a" * 16, "failure_mode": "Unchecked amount", "evidence": "src/payments/charge.py:2 `return db_write(amount)`"}]


def built():
    catalog = Catalog()
    catalog.add_registry("Shop", "api", "https://github.com/acme/shop")
    catalog.add_code("Shop/api", CODE, FINDINGS, repo_url="https://github.com/acme/shop")
    catalog.add_inventory(inventory_import.parse(CSV, "csv")["accepted"] + inventory_import.parse(JSON, "json")["accepted"], scope="portfolio-1")
    catalog.link()
    return catalog


# --- every entity has a type and a gated URI --------------------------------------------------------------------

@pytest.mark.parametrize("cls", ["Project", "Workspace", "Component", "CodeLocation", "TrustBoundary", "DataStore", "Secret"])
def test_a_minted_uri_has_the_type_of_its_class_and_is_stable(cls):
    one, two = Catalog(), Catalog()
    a, b = one.mint(cls, "inventory", "portfolio-1", "id-1"), two.mint(cls, "inventory", "portfolio-1", "id-1")
    assert a == b and a.startswith(f"fmea:{cls.lower()}-") and one.type_of(a) == cls
    assert one.mint(cls, "inventory", "portfolio-1", "id-2") != a and one.mint(cls, "inventory", "portfolio-2", "id-1") != a


def test_an_unknown_type_cannot_be_minted():
    with pytest.raises(ontology.OntologyError):
        Catalog().mint("Username", "code", "p", "root")


def test_every_entry_of_a_built_catalog_has_a_type_matching_its_uri_and_a_source():
    catalog = built()
    assert len(catalog.entries) > 12
    for uri, entry in catalog.entries.items():
        assert ontology._class_of(uri, catalog.vocab) == entry.type and entry.source in {"code", "inventory", "registry", "scan"}


def test_the_gate_accepts_cataloged_entities_and_rejects_everything_else_with_a_logged_reason():
    catalog = built()
    uris = {e.label: u for u, e in catalog.entries.items()}
    service, component = uris["Payments API"], uris["src/payments/charge.py"]
    accepted, rejected = catalog.gate([(service, "implementedBy", component), (component, "dependsOn", uris["src/app.py"])])
    assert len(accepted) == 2 and not rejected
    bad = [("fmea:component-0000000000000000", "dependsOn", component),       # a subject nobody cataloged
           (component, "dependsOn", "fmea:component-ffffffffffffffff"),      # an object nobody cataloged
           (component, "dependsOn", uris["Orders DB"]),                      # a DataStore where a Component is required
           (uris["Orders DB"], "implementedBy", component),                  # wrong subject type for the predicate
           (component, "invented", component), "nonsense"]
    accepted, rejected = catalog.gate(bad)
    assert accepted == [] and len(rejected) == 6 and all(r["reason"] for r in rejected)
    assert [e["event"] for e in catalog.log].count("gate_rejected") >= 6


def test_the_catalog_triples_are_valid_ontology_data_and_pass_the_gate():
    catalog = built()
    triples = catalog.triples()
    ontology.validate(triples)
    accepted, rejected = catalog.gate(triples)
    assert not rejected and len(accepted) == len(triples)
    assert any(p == "implementedBy" for _, p, _ in triples)


# --- inventory import --------------------------------------------------------------------------------------------

def test_the_csv_fixture_is_ingested_and_unmapped_rows_are_rejected_with_reasons():
    parsed = inventory_import.parse(CSV, "csv")
    assert [e["external_id"] for e in parsed["accepted"]] == ["svc-pay", "svc-auth", "db-orders", "s3-exports", "vault-main", "zone-dmz"]
    assert {e["external_id"]: e["type"] for e in parsed["accepted"]} == {
        "svc-pay": "Component", "svc-auth": "Component", "db-orders": "DataStore", "s3-exports": "DataStore",
        "vault-main": "Secret", "zone-dmz": "TrustBoundary"}
    assert [(r["row"], r["reason"]) for r in parsed["rejected"]] == [
        (7, "missing id"), (8, "unmapped class 'mainframe'"), (9, "missing name"), (10, "duplicate id in this file")]


def test_the_json_fixture_is_ingested_the_class_is_case_insensitive_and_labels_are_sanitised():
    parsed = inventory_import.parse(JSON, "json")
    assert [e["external_id"] for e in parsed["accepted"]] == ["vm-1", "q-1", "svc-notes"]
    notes = next(e for e in parsed["accepted"] if e["external_id"] == "svc-notes")
    assert notes["label"] == "Notes alert(1) service"                       # the tags are gone; the label is plain text
    assert [r["reason"] for r in parsed["rejected"]] == ["unmapped class 'Mainframe'", "missing id"]


def test_a_rejected_row_never_becomes_an_entity():
    catalog = Catalog()
    parsed = inventory_import.parse(CSV, "csv")
    catalog.add_inventory(parsed["accepted"], scope="portfolio-1")
    labels = {e.label for e in catalog.entries.values()}
    assert "HR SaaS" not in labels and "No Id Service" not in labels and len(catalog.entries) == 6


@pytest.mark.parametrize("text,fmt", [("x" * (inventory_import.MAX_BYTES + 1), "csv"), ("{not json", "json"), ('{"result": 5}', "json"),
                                      ("a,b\n" + "1,2\n" * (inventory_import.MAX_ROWS + 1), "csv"), ("id,name\n", "xml")])
def test_a_file_that_cannot_be_read_is_refused_as_a_whole(text, fmt):
    with pytest.raises(inventory_import.InventoryError):
        inventory_import.parse(text, fmt)


def test_a_long_field_rejects_its_row_only():
    long = "x" * (inventory_import.FIELD_LIMIT + 1)
    parsed = inventory_import.parse(f"id,name,class\na,{long},service\nb,ok,service\n", "csv")
    assert [e["external_id"] for e in parsed["accepted"]] == ["b"] and "longer" in parsed["rejected"][0]["reason"]


# --- linking and resolve -----------------------------------------------------------------------------------------

def test_a_service_links_to_a_code_component_only_by_an_exact_repo_and_path_match():
    catalog = built()
    uris = {e.label: u for u, e in catalog.entries.items()}
    assert catalog._links[uris["Payments API"]] == [uris["src/payments/charge.py"]]
    assert catalog._links[uris["Batch worker"]] == [uris["jobs/cleanup.py"]]
    assert uris["Auth Gateway"] not in catalog._links                              # no repo or path: stays an estate entity
    notes = next(u for u, e in catalog.entries.items() if e.external_id == "svc-notes")
    assert notes not in catalog._links                                             # repo acme/other: no exact match, so no link
    assert any(e["event"] == "unlinked" for e in catalog.log)


def test_resolve_maps_an_event_by_inventory_id_to_the_code_component_and_keeps_the_estate_uri():
    catalog = built()
    uris = {e.label: u for u, e in catalog.entries.items()}
    hit = catalog.resolve({"service": "svc-pay"})
    assert hit == {"uri": uris["src/payments/charge.py"], "type": "Component", "via": "inventory-id", "estate": uris["Payments API"]}
    assert catalog.resolve({"resource_id": "db-orders"}) == {"uri": uris["Orders DB"], "type": "DataStore", "via": "inventory-id", "estate": uris["Orders DB"]}


def test_resolve_maps_a_stack_frame_to_the_code_location_of_the_finding_and_otherwise_to_the_file():
    catalog = built()
    location = next(u for u, e in catalog.entries.items() if e.type == "CodeLocation")
    assert catalog.entries[location].label == "src/payments/charge.py:2"
    assert catalog.resolve({"file": "src/payments/charge.py", "line": 2, "repo": "acme/shop"}) == {
        "uri": location, "type": "CodeLocation", "via": "code-location", "estate": None}
    hit = catalog.resolve({"file": "src/payments/charge.py", "line": 99, "repo": "https://github.com/acme/shop.git"})
    assert hit["type"] == "Component" and hit["via"] == "file"


@pytest.mark.parametrize("event", [{"service": "svc-unknown"}, {"file": "src/payments/charg.py"}, {"file": "other/charge.py", "repo": "acme/shop"}, {}, {"host": "x"}])
def test_resolve_never_guesses(event):
    catalog = built()
    assert catalog.resolve(event) is None and catalog.log[-1]["event"] == "unresolved"


# --- degree cap --------------------------------------------------------------------------------------------------

def test_an_auth_middleware_called_by_sixty_handlers_keeps_the_cap_and_nothing_else_loses_an_edge():
    files = {"middleware/auth.py": "def check_auth(r):\n    return True\n", "svc/db.py": "def query(x):\n    return x\n"}
    for i in range(60):
        files[f"handlers/h{i}.py"] = f"from middleware.auth import check_auth\nfrom svc.db import query\n\n\ndef handle_{i}(r):\n    check_auth(r)\n    return {i}\n"
    files["handlers/h0.py"] += "    query(1)\n"
    catalog = Catalog()
    edges = catalog.add_code("Shop/api", files, repo_url="acme/shop")
    auth = next(u for u, e in catalog.entries.items() if e.label == "middleware/auth.py")
    assert sum(1 for a, b, _ in edges if auth in (a, b)) == 60
    kept, dropped = entity_graph.cap_edges({(a, b): n for a, b, n in edges})
    assert sum(1 for a, b, _ in kept if auth in (a, b)) == entity_graph.DEFAULT_CAP == 25
    assert dropped == [{"node": auth, "dropped": 35, "reason": "degree_capped"}]
    assert len(kept) == len(edges) - 35                                              # every other edge survived
    assert kept == entity_graph.cap_edges({(a, b): n for a, b, n in reversed(edges)})[0]      # deterministic, order-free


def test_the_cap_applies_to_both_directions_and_prefers_heavier_edges():
    edges = {("hub", f"n{i}"): 1 for i in range(10)} | {(f"m{i}", "hub"): 1 for i in range(10)} | {("hub", "heavy"): 50}
    kept, dropped = entity_graph.cap_edges(edges, cap=5)
    assert sum(1 for a, b, _ in kept if "hub" in (a, b)) == 5 and ("hub", "heavy", 50) in kept and dropped[0]["node"] == "hub"


def test_the_default_cap_is_the_vocabulary_value():
    assert ontology.load_vocab()["catalog"]["degree_cap"] == entity_graph.DEFAULT_CAP == 25


# --- storage and routes -------------------------------------------------------------------------------------------

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "fmea.db")
    from api.main import app
    return TestClient(app)


def test_the_import_route_stores_entities_and_logs_rejections_and_a_reimport_replaces_not_duplicates(client):
    portfolio = client.post("/api/portfolios", json={"name": "Shop"}).json()
    url = f"/api/portfolios/{portfolio['id']}/inventory"
    assert client.get(url).json() == {"entries": [], "rejections": []}
    first = client.post(url, json={"format": "csv", "content": CSV})
    assert first.status_code == 201 and first.json()["accepted"] == 6 and len(first.json()["rejected"]) == 4
    stored = client.get(url).json()
    assert len(stored["entries"]) == 6 and len(stored["rejections"]) == 4
    assert {e["external_id"] for e in stored["entries"]} == {"svc-pay", "svc-auth", "db-orders", "s3-exports", "vault-main", "zone-dmz"}
    assert all(e["uri"].startswith("fmea:") for e in stored["entries"])
    client.post(url, json={"format": "csv", "content": CSV})
    assert len(client.get(url).json()["entries"]) == 6                                  # same URIs: replaced
    client.post(url, json={"format": "json", "content": JSON})
    assert len(client.get(url).json()["entries"]) == 9


def test_the_import_route_refuses_bad_input_plainly(client):
    portfolio = client.post("/api/portfolios", json={"name": "Shop"}).json()
    url = f"/api/portfolios/{portfolio['id']}/inventory"
    assert client.post(url, json={"format": "xml", "content": "x"}).status_code == 422
    assert client.post(url, json={"format": "json", "content": "{nope"}).status_code == 422
    assert client.post("/api/portfolios/9999/inventory", json={"format": "csv", "content": CSV}).status_code == 404
    assert client.get("/api/portfolios/9999/inventory").status_code == 404
    assert client.get(url).json()["entries"] == []


def test_importing_needs_ci_config_and_reading_needs_read():
    from api.policy import POLICY, ROLE_PERMISSIONS
    assert POLICY[("POST", "/api/portfolios/{portfolio_id}/inventory")] == "ci_config"
    assert POLICY[("GET", "/api/portfolios/{portfolio_id}/inventory")] == "read"
    assert "ci_config" not in ROLE_PERMISSIONS["risk_manager"] and "ci_config" in ROLE_PERMISSIONS["security_engineer"]


def test_the_catalog_makes_no_model_or_network_call():
    import ast
    root = Path(__file__).resolve().parent.parent
    banned = {"openai", "httpx", "requests", "urllib", "socket", "agents", "core.llm", "core.providers"}
    for module in ("core/catalog.py", "core/inventory_import.py", "core/entity_graph.py"):
        tree = ast.parse((root / module).read_text(encoding="utf-8"))
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert not {n for n in names if any(n == b or n.startswith(b + ".") for b in banned)}, module


def test_a_database_at_version_3_upgrades_to_4_and_gains_both_inventory_tables(tmp_path, monkeypatch):
    """B-062: schema changes are numbered migrations; get_db no longer runs DDL, so a table added any other way would not exist."""
    import sqlite3
    from memory import migrations
    path = tmp_path / "v3.db"
    migrations.forget()
    migrations.ensure_schema(path, db.MIGRATIONS[:3])
    assert migrations.user_version(path) == 3
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO portfolios (name, created_at) VALUES ('Old', 'x')")
    conn.commit()
    assert not {"inventory_entries", "inventory_rejections"} & {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    migrations.forget()
    monkeypatch.setattr(db, "_DB_PATH", path)
    assert db.portfolio_exists(1)                                                   # opens the database through get_db, which upgrades it
    assert migrations.user_version(path) == max(m.version for m in db.MIGRATIONS) >= 4
    conn = sqlite3.connect(path)
    assert {"inventory_entries", "inventory_rejections"} <= {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert conn.execute("SELECT name FROM portfolios").fetchone()[0] == "Old"      # existing data survived
    conn.close()
    migrations.forget()
