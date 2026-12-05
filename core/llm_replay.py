"""
core/llm_replay.py — B-073 (ADR-036): record and replay of the raw provider call.

Modes (FMEA_LLM_MODE): live (default, nothing here runs), record, replay. Recordings are JSON lines in
FMEA_LLM_RECORDING_DIR, keyed by a hash of the whole request, never by call order. An entry holds the reply and
its usage, not the prompt, key or endpoint. In replay a missing entry is a ReplayMiss; there is no live fallback.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from types import SimpleNamespace

from core.telemetry import current_stage

FORMAT_VERSION = 1
_lock = threading.Lock()
_entries: dict[str, dict] | None = None


class ReplayMiss(RuntimeError):
    """Replay found no recording for this request (the prompt, model or settings changed since it was made)."""


def mode() -> str:
    return os.environ.get("FMEA_LLM_MODE", "live").strip().lower() or "live"


def _file() -> Path:
    directory = os.environ.get("FMEA_LLM_RECORDING_DIR")
    if not directory:
        raise ReplayMiss("FMEA_LLM_RECORDING_DIR is not set")
    return Path(directory) / "calls.jsonl"


def _reset() -> None:
    global _entries
    _entries = None


def request_key(provider_id: str, kw: dict) -> str:
    canonical = json.dumps({"provider": provider_id, "request": kw}, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def _load() -> dict[str, dict]:
    global _entries
    if _entries is None:
        path = _file()
        _entries = {}
        if path.exists():
            for line in path.read_text().splitlines():
                entry = json.loads(line)
                _entries[entry["key"]] = entry
    return _entries


def record_call(client, provider_id: str, kw: dict):
    started = time.perf_counter()
    response = client.chat.completions.create(**kw)
    duration = time.perf_counter() - started
    choice = response.choices[0]
    usage = response.usage
    entry = {
        "v": FORMAT_VERSION, "key": request_key(provider_id, kw), "stage": current_stage(), "model": kw.get("model", ""),
        "text": choice.message.content, "finish_reason": choice.finish_reason,
        "refusal": bool(getattr(choice.message, "refusal", None)),
        "prompt_tokens": (usage.prompt_tokens or 0) if usage else 0,
        "completion_tokens": (usage.completion_tokens or 0) if usage else 0,
        "duration_s": round(duration, 3),
    }
    with _lock:
        path = _file()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as f:
            f.write(json.dumps(entry) + "\n")
        if _entries is not None:
            _entries[entry["key"]] = entry
    return response


def replay_call(provider_id: str, kw: dict):
    key = request_key(provider_id, kw)
    with _lock:
        entry = _load().get(key)
    if entry is None:
        raise ReplayMiss(f"No recording for this request in stage '{current_stage()}' (key {key[:12]}). "
                         "The prompt, model or settings changed; make a new recording.")
    time.sleep(entry["duration_s"] * float(os.environ.get("FMEA_LLM_REPLAY_SCALE", "0.02")))
    message = SimpleNamespace(content=entry["text"], refusal="refused" if entry["refusal"] else None)
    return SimpleNamespace(
        choices=[SimpleNamespace(finish_reason=entry["finish_reason"], message=message)],
        usage=SimpleNamespace(prompt_tokens=entry["prompt_tokens"], completion_tokens=entry["completion_tokens"]))


STUB_CLIENT = object()      # replay needs no client: `_create` answers from the recording
