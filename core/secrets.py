"""
core/secrets.py — B-042 (ADR-026): provider keys encrypted at rest.

FMEA_SECRET_KEY (a Fernet key: `python -m core.secrets` prints a new one) encrypts every key the
user enters in Settings. Without it keys are stored as plain text, which is only acceptable for
local development; /api/health reports which mode is active. Keys given as environment variables
are never written to disk.
"""

from __future__ import annotations

import logging
import os

from cryptography.fernet import Fernet, InvalidToken

log = logging.getLogger(__name__)
PREFIX = "enc:v1:"


class SecretKeyMissing(RuntimeError):
    """A key or token was about to be stored but FMEA_SECRET_KEY is not set: nothing is ever stored in plain text (B-090)."""

    MESSAGE = ("Keys and tokens are only stored encrypted. Set FMEA_SECRET_KEY first (python -m core.secrets prints a new "
               "one), restart, and save it again. A key given as an environment variable needs no secret key.")

    def __init__(self):
        super().__init__(self.MESSAGE)


class SecretKeyError(RuntimeError):
    """FMEA_SECRET_KEY is set but is not a valid Fernet key."""


def cipher() -> Fernet | None:
    key = os.environ.get("FMEA_SECRET_KEY", "").strip()
    if not key:
        return None
    try:
        return Fernet(key.encode())
    except Exception as exc:
        raise SecretKeyError("FMEA_SECRET_KEY is not a valid key. Generate one with: python -m core.secrets") from exc


def key_storage() -> str:
    return "encrypted" if os.environ.get("FMEA_SECRET_KEY", "").strip() else "plaintext"


def encrypt(value: str) -> str:
    c = cipher()
    if c is None:
        raise SecretKeyMissing()
    return PREFIX + c.encrypt(value.encode()).decode()


def decrypt(value: str) -> str | None:
    """Plain text for a stored value, or None if it is encrypted and cannot be opened with the current key."""
    if not value.startswith(PREFIX):
        return value
    c = cipher()
    if c is None:
        log.error("A stored key is encrypted but FMEA_SECRET_KEY is not set")
        return None
    try:
        return c.decrypt(value[len(PREFIX):].encode()).decode()
    except InvalidToken:
        log.error("A stored key could not be decrypted: FMEA_SECRET_KEY has changed")
        return None


def undecryptable_providers() -> list[str]:
    """Providers whose stored key cannot be opened with the current FMEA_SECRET_KEY (changed or missing)."""
    from core.settings import get_setting
    keys = sorted(pid for pid, k in (get_setting("api_keys") or {}).items() if k and decrypt(k) is None)
    repo = ((get_setting("repo_credentials") or {}).get("github") or {})
    return keys + sorted(f"github:{owner}" for owner, v in repo.items() if v and decrypt(v) is None)


def plaintext_keys() -> list[str]:
    """Stored keys and tokens that are not encrypted: saved before B-090, when a missing secret key allowed plain text."""
    from core.settings import get_setting
    keys = sorted(pid for pid, k in (get_setting("api_keys") or {}).items() if k and not k.startswith(PREFIX))
    repo = ((get_setting("repo_credentials") or {}).get("github") or {})
    return keys + sorted(f"github:{owner}" for owner, v in repo.items() if v and not v.startswith(PREFIX))


def plaintext_message(names: list[str]) -> str:
    return ("" if not names else "These keys are stored in plain text: " + ", ".join(names) + ". Set FMEA_SECRET_KEY "
            "(python -m core.secrets prints a new one) and restart: they are then encrypted on start.")


def encrypt_stored_keys() -> None:
    """Encrypt keys saved as plain text before a secret key was configured. No-op without a secret key."""
    from core.settings import get_setting, set_setting
    if cipher() is None:
        return
    keys = dict(get_setting("api_keys") or {})
    changed = {pid: encrypt(k) for pid, k in keys.items() if k and not k.startswith(PREFIX)}
    if changed:
        set_setting("api_keys", {**keys, **changed})
    repo = dict(get_setting("repo_credentials") or {})
    github = dict(repo.get("github") or {})
    plain = {owner: encrypt(v) for owner, v in github.items() if v and not v.startswith(PREFIX)}
    if plain:
        set_setting("repo_credentials", {**repo, "github": {**github, **plain}})


if __name__ == "__main__":
    print(Fernet.generate_key().decode())
