"""
B-090 — no provider key or repository token is ever stored in plain text.

  AC  with no FMEA_SECRET_KEY, saving a provider key or a repository token never writes it to disk in plain text
  AC  an install with existing plain-text keys reports them in /api/health and tells the user what to do;
      with a secret key they are migrated encrypted
  AC  the customer statement's "no key written in plain text" claim holds without conditions
"""
import pytest
from fastapi.testclient import TestClient

import core.providers as providers
import core.repo_credentials as repo_credentials
import core.settings as settings
from core.secrets import SecretKeyMissing, encrypt_stored_keys, plaintext_keys

SECRET = "mJ1v0m2n4o6q8s0u2w4y6A8C0E2G4I6K8M0O2Q4S6U8="      # a valid Fernet key (tests only)
KEY = "sk-test-plain-key-12345"
TOKEN = "ghp_exampletoken0123456789abcdefghij"


@pytest.fixture
def client():
    from api.main import app
    return TestClient(app)


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    monkeypatch.delenv("FMEA_SECRET_KEY", raising=False)
    for p in providers.PROVIDERS.values():
        monkeypatch.delenv(p["env_var"], raising=False)
    return tmp_path / "settings.json"


def on_disk(path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def test_without_a_secret_key_a_provider_key_is_refused_and_nothing_is_written(store):
    with pytest.raises(SecretKeyMissing):
        providers.set_api_key("openai", KEY)
    assert KEY not in on_disk(store) and providers.get_api_key("openai") is None


def test_without_a_secret_key_a_repository_token_is_refused_and_nothing_is_written(store):
    with pytest.raises(SecretKeyMissing):
        repo_credentials.set_token("acme", TOKEN)
    assert TOKEN not in on_disk(store) and repo_credentials.token_for("acme") is None


def test_the_routes_refuse_with_a_message_that_says_what_to_do(store, client, monkeypatch):
    monkeypatch.setattr(providers, "verify_key", lambda pid, key: "valid")
    monkeypatch.setattr(repo_credentials, "verify_token", lambda token: "valid")
    key = client.put("/api/settings/providers/openai/key", json={"api_key": KEY})
    token = client.put("/api/settings/repo-credentials", json={"owner": "acme", "token": TOKEN})
    for response in (key, token):
        assert response.status_code == 409
        assert "FMEA_SECRET_KEY" in response.json()["detail"] and "python -m core.secrets" in response.json()["detail"]
        assert KEY not in response.text and TOKEN not in response.text
    assert KEY not in on_disk(store) and TOKEN not in on_disk(store)


def test_a_key_given_as_an_environment_variable_still_works_without_a_secret_key(store, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    assert providers.get_api_key("openai") == KEY and plaintext_keys() == []


def test_with_a_secret_key_both_are_saved_encrypted(store, monkeypatch):
    monkeypatch.setenv("FMEA_SECRET_KEY", SECRET)
    providers.set_api_key("openai", KEY)
    repo_credentials.set_token("acme", TOKEN)
    assert KEY not in on_disk(store) and TOKEN not in on_disk(store)
    assert providers.get_api_key("openai") == KEY and repo_credentials.token_for("acme") == TOKEN


def legacy(store):
    settings.set_setting("api_keys", {"openai": KEY})
    settings.set_setting("repo_credentials", {"github": {"acme": TOKEN}})


def test_existing_plaintext_keys_are_reported_by_health_with_what_to_do(store, client):
    legacy(store)
    body = client.get("/api/health").json()
    assert body["plaintext_keys"] == ["openai", "github:acme"]
    assert "FMEA_SECRET_KEY" in body["key_storage_message"] and "python -m core.secrets" in body["key_storage_message"]
    assert KEY not in client.get("/api/health").text and TOKEN not in client.get("/api/health").text
    assert providers.get_api_key("openai") == KEY            # an existing install keeps working while it is told


def test_existing_plaintext_keys_are_migrated_encrypted_when_a_secret_key_is_set(store, client, monkeypatch):
    legacy(store)
    monkeypatch.setenv("FMEA_SECRET_KEY", SECRET)
    encrypt_stored_keys()
    assert KEY not in on_disk(store) and TOKEN not in on_disk(store)
    body = client.get("/api/health").json()
    assert body["plaintext_keys"] == [] and body["key_storage_message"] == ""
    assert providers.get_api_key("openai") == KEY and repo_credentials.token_for("acme") == TOKEN
