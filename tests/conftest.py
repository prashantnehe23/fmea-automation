"""
Shared test setup (B-015).

Every API route requires a session. Most existing tests exercise route logic, not sign-in, so they
run as a signed-in admin through FastAPI's dependency override (test-only; production has no
switch that disables authentication). Tests of the sign-in itself ask for the `real_auth` fixture.
"""

import pytest
from fastapi import Request


def _fake_admin(request: Request):
    user = {"id": 0, "username": "test-admin", "display_name": "Test Admin", "role": "admin"}
    request.state.user = user
    return user


@pytest.fixture(autouse=True)
def _signed_in_as_admin(request):
    from api.main import app
    from api.policy import enforce

    if "real_auth" in request.fixturenames:
        yield
        return
    app.dependency_overrides[enforce] = _fake_admin
    yield
    app.dependency_overrides.pop(enforce, None)


@pytest.fixture
def real_auth():
    """Marker: run the test against the real sign-in and policy."""
    return True


@pytest.fixture(autouse=True)
def _a_secret_key_so_keys_can_be_saved(monkeypatch):
    """B-090: without FMEA_SECRET_KEY no key or token is stored at all. Tests that exercise that delete it themselves."""
    monkeypatch.setenv("FMEA_SECRET_KEY", "mJ1v0m2n4o6q8s0u2w4y6A8C0E2G4I6K8M0O2Q4S6U8=")


@pytest.fixture(autouse=True)
def _record_mode_allowed_in_tests(monkeypatch):
    """B-092: record mode needs FMEA_LLM_ALLOW_RECORD=1. The record/replay tests record on purpose; the guard's own tests delete it."""
    monkeypatch.setenv("FMEA_LLM_ALLOW_RECORD", "1")


@pytest.fixture(autouse=True)
def _no_outbound_urlopen(monkeypatch):
    """B-080: a test must never reach the network. urllib.request.urlopen refuses every host but loopback unless the test patches it itself."""
    import urllib.error
    import urllib.request
    from urllib.parse import urlparse

    real = urllib.request.urlopen

    def guarded(url, *args, **kwargs):
        target = url.full_url if hasattr(url, "full_url") else str(url)
        if urlparse(target).hostname not in ("127.0.0.1", "localhost", "::1"):
            raise urllib.error.URLError(f"outbound call blocked in tests: {target}")
        return real(url, *args, **kwargs)

    monkeypatch.setattr(urllib.request, "urlopen", guarded)
