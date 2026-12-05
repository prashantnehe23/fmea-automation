"""
B-065 — the threat model and the customer data-flow statement match the code.

  AC  each boundary in docs/THREAT-MODEL.md names its control and at least one test that exists
  AC  the customer statement's evidence is real: every citation points at a line that holds the quoted text,
      every named test exists, and the landing-page claims it lists are on the page
  (plus the tests that prove statements no other test covered)
"""
import ast
import json
import re
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
THREAT = (ROOT / "docs" / "THREAT-MODEL.md").read_text(encoding="utf-8")
FLOW = (ROOT / "docs" / "CUSTOMER-DATA-FLOW.md").read_text(encoding="utf-8")
CITE = re.compile(r"`([\w./-]+\.\w+):(\d+) «([^»]+)»`")
TEST = re.compile(r"`(tests/[\w./-]+\.py)(?:::(\w+))?`")


def rows(doc: str, first_cell: str) -> list[list[str]]:
    out = []
    for line in doc.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if line.startswith("|") and re.fullmatch(first_cell, cells[0]):
            out.append(cells)
    return out


LINE_DRIFT = 30        # other work edits these files; a citation may be this many lines off before the document must be refreshed


def test_every_citation_points_at_code_that_still_holds_the_quoted_text_near_the_cited_line():
    cites = CITE.findall(THREAT) + CITE.findall(FLOW)
    assert len(cites) >= 30
    for path, line, text in cites:
        lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
        found = [n for n, l in enumerate(lines, 1) if text in l]
        assert found, f"{path}: «{text}» no longer exists, so the control it cites is gone or renamed"
        assert min(abs(n - int(line)) for n in found) <= LINE_DRIFT, f"{path}:{line} «{text}» has moved to line {found[0]}: refresh the document"


def test_every_named_test_exists():
    named = TEST.findall(THREAT) + TEST.findall(FLOW)
    assert len(named) >= 40
    for path, name in named:
        source = (ROOT / path).read_text(encoding="utf-8")
        assert not name or re.search(rf"^(?:async )?def {name}\(", source, re.M), f"{path}::{name} does not exist"


def test_each_boundary_names_a_control_with_a_citation_or_code_path_and_at_least_one_test():
    boundaries = rows(THREAT, r"TB-\d+")
    assert [r[0] for r in boundaries] == [f"TB-{i}" for i in range(1, len(boundaries) + 1)] and len(boundaries) >= 16
    for cells in boundaries:
        _id, _boundary, _threat, control, tests, residual = cells
        assert control and TEST.search(tests), f"{_id} has no test"
        assert CITE.search(control) or _id in {"TB-10", "TB-16"}, f"{_id} cites no code"
        assert residual


def test_every_gap_mentioned_in_a_row_is_defined_in_the_gaps_table_and_has_a_proposal():
    defined = {r[0]: r for r in rows(THREAT, r"G-\d+")}
    mentioned = set(re.findall(r"G-\d+", THREAT.split("## 3.")[0] + FLOW))
    assert mentioned <= set(defined), mentioned - set(defined)
    assert all(r[3] for r in defined.values())


def test_every_customer_claim_has_code_evidence_and_a_test():
    claims = rows(FLOW, r"C\d+")
    assert len(claims) >= 12
    for cells in claims:
        assert CITE.search(cells[2]) and TEST.search(cells[3]), cells[0]


def test_the_landing_page_statements_in_the_flow_document_are_on_the_page_and_nothing_else_about_data_is():
    page = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (ROOT / "landing" / "index.html").read_text(encoding="utf-8")))
    listed = [cells[1] for cells in rows(FLOW, r"L\d+")]
    assert len(listed) == 9
    covered = []
    for text in listed:
        assert text in page, f"«{text}» is not on the landing page"
        covered += [m.span() for m in re.finditer(re.escape(text), page)]
    keywords = r"redacted|stays in the environment|handled as data|encrypted|treated as untrusted|your environment"
    for m in re.finditer(keywords, page):
        assert any(a <= m.start() < b for a, b in covered), f"a data or security claim on the page is not in the statement: ...{page[max(0, m.start() - 60):m.end() + 60]}..."


# --- statements no other test proved ---------------------------------------------------------------------------

def test_the_front_end_never_renders_raw_html():
    sources = [p for p in (ROOT / "frontend" / "src").rglob("*") if p.suffix in {".js", ".jsx", ".ts", ".tsx"}]
    assert sources
    for path in sources:
        text = path.read_text(encoding="utf-8")
        assert "dangerouslySetInnerHTML" not in text and ".innerHTML" not in text, path


def test_an_environment_key_is_never_written_to_disk(tmp_path, monkeypatch):
    import core.settings as settings
    from core import providers
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-only-0123456789abcdefghij")
    assert providers.get_api_key("openai") == "sk-env-only-0123456789abcdefghij"
    settings.set_setting("source_retention_days", 7)                       # any settings write
    providers.set_api_key("mistral", "another-key-value-1234567890")       # a key saved through Settings
    assert "sk-env-only" not in (tmp_path / "settings.json").read_text(encoding="utf-8")


def test_telemetry_stores_no_prompt_or_reply(tmp_path, monkeypatch):
    import memory.db as db
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "fmea.db")
    db.get_db().close()
    conn = sqlite3.connect(tmp_path / "fmea.db")
    columns = {r[1] for r in conn.execute("PRAGMA table_info(telemetry)")}
    conn.close()
    assert columns == {"id", "run_id", "scan_id", "workspace_id", "agent", "duration_ms", "prompt_tokens",
                       "completion_tokens", "error", "cost_usd", "ts"}


def test_the_cbom_and_the_inventory_carry_no_key_bytes():
    from core import cbom, crypto_scan, ontology
    key = "s3cretKEYbytes!!"
    inventory = crypto_scan.scan({"a.py": f'from Crypto.Cipher import AES\ndef f():\n    return AES.new(b"{key}", AES.MODE_GCM)\n'})
    assert inventory["findings"]
    exported = json.dumps(inventory) + cbom.dumps(cbom.to_cbom(inventory)) + ontology.to_turtle(crypto_scan.to_triples(inventory))
    assert key not in exported


def test_the_only_outbound_connections_are_the_ones_the_statement_lists():
    network = {"urllib.request", "httpx", "requests", "openai", "socket", "http.client", "aiohttp", "smtplib", "urllib3"}
    found = {}
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT).as_posix()
        if rel.split("/")[0] in {"tests", "benchmarks", "scripts", "frontend", "node_modules"} or "/." in "/" + rel:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        hit = sorted(m for m in names if any(m == b or m.startswith(b + ".") for b in network))
        if hit:
            found[rel] = hit
    # GitHub fetch and token check; the OSV vulnerability lookup (B-080 phase 2); the model provider client and its error types; OIDC; the public price list;
    # core/llm_replay.py only builds fake provider errors for fault injection (B-070) and opens no connection
    assert set(found) == {"core/github_fetcher.py", "core/repo_credentials.py", "core/llm.py", "core/llm_errors.py",
                          "core/provider_block.py", "core/providers.py", "core/oidc.py", "core/costs.py", "core/llm_replay.py", "core/osv.py"}, found
