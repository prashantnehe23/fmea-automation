"""
core/repo_credentials.py — B-043 (ADR-027 point 9): access tokens for private GitHub repositories.

A fine-grained personal access token is scoped to one GitHub owner (a user or an organisation), so
credentials are stored per owner. The owner "*" is a catch-all for classic tokens that span owners.
Tokens are encrypted at rest with FMEA_SECRET_KEY (core/secrets.py), are never returned by the API
after saving, and are only ever sent to api.github.com as a bearer token. The fetcher looks the
token up itself, so nothing that reaches a model, a log or the telemetry table carries it.
"""

from __future__ import annotations

import re
import threading
import urllib.error
import urllib.request

from core.providers import mask_key
from core.secrets import decrypt, encrypt
from core.settings import get_setting, set_setting

SETTING = "repo_credentials"
_lock = threading.Lock()
_TOKEN = re.compile(r"^[\x21-\x7e]{10,255}$")        # printable ASCII, no spaces or newlines


def valid_token_shape(token: str) -> bool:
    return bool(_TOKEN.match(token))


def normalise_owner(owner: str | None) -> str:
    cleaned = (owner or "").strip().lower()
    return "*" if cleaned in ("", "*") else cleaned


def _config() -> dict:
    return dict(get_setting(SETTING) or {})


def _github() -> dict:
    return dict(_config().get("github") or {})


def _repo_lists() -> dict:
    return dict(_config().get("repos") or {})


class RepoNotAllowed(Exception):
    """The stored token that would be used is limited to other repositories (B-064)."""


def _normalise_repos(repos: list[str] | None) -> list[str]:
    return sorted({r.strip().lower() for r in (repos or []) if r and r.strip()})


def set_token(owner: str | None, token: str, repos: list[str] | None = None) -> str:
    """Store a token for an owner. *repos* limits it to those repositories (owner/repo or owner/*); with none it reaches
    everything the token reaches, as before (B-064)."""
    key = normalise_owner(owner)
    allowed = _normalise_repos(repos)
    with _lock:
        config = _config()
        github, lists = dict(config.get("github") or {}), dict(config.get("repos") or {})
        github[key] = encrypt(token.strip())
        if allowed:
            lists[key] = allowed
        else:
            lists.pop(key, None)
        set_setting(SETTING, {"github": github, "repos": lists})
    return key


def remove(owner: str | None) -> bool:
    key = normalise_owner(owner)
    with _lock:
        config = _config()
        github, lists = dict(config.get("github") or {}), dict(config.get("repos") or {})
        if key not in github:
            return False
        del github[key]
        lists.pop(key, None)
        set_setting(SETTING, {"github": github, "repos": lists})
    return True


def check_allowed(owner: str, repo: str) -> None:
    """Refuse a repository that the stored token which would be used is not allowed to reach (B-064). A token without a
    list is unrestricted. Raises RepoNotAllowed with a plain message."""
    store, lists = _github(), _repo_lists()
    for key in (normalise_owner(owner), "*"):
        if store.get(key) and (decrypt(store[key]) or None):
            allowed = lists.get(key)
            if allowed and f"{owner.lower()}/{repo.lower()}" not in allowed and f"{owner.lower()}/*" not in allowed:
                raise RepoNotAllowed(f"The stored token for {key if key != '*' else 'every owner'} is limited to {', '.join(allowed)} "
                                     f"and cannot be used for {owner}/{repo}. Ask an administrator to add it in Settings.")
            return


def token_for(owner: str | None) -> str | None:
    """The token for a GitHub owner: the owner's own, else the catch-all, else None."""
    store = _github()
    for key in (normalise_owner(owner), "*"):
        value = store.get(key)
        token = decrypt(value) if value else None
        if token:
            return token
    return None


def list_credentials() -> list[dict]:
    """Owners with a stored token and a masked hint. Never the token itself."""
    return [
        {"provider": "github", "owner": owner, "hint": mask_key(decrypt(value)),
         **({"repos": _repo_lists()[owner]} if _repo_lists().get(owner) else {})}          # a limited token lists its repositories
        for owner, value in sorted(_github().items())
    ]


def verify_token(token: str) -> str:
    """Ask GitHub whether the token is accepted: "valid", "invalid" (401) or "unverified" (could not tell)."""
    req = urllib.request.Request(
        "https://api.github.com/user",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "User-Agent": "fmea-automation/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10):
            return "valid"
    except urllib.error.HTTPError as exc:
        return "invalid" if exc.code == 401 else "unverified"
    except Exception:
        return "unverified"
