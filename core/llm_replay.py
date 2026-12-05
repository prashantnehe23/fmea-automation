"""
core/llm_replay.py — B-073 (ADR-036): record and replay of the raw provider call.

Modes (FMEA_LLM_MODE): live (default, nothing here runs), record, replay. Recordings are JSON lines in
FMEA_LLM_RECORDING_DIR, keyed by a hash of the whole request, never by call order. An entry holds the reply and
its usage, not the prompt, key or endpoint. In replay a missing entry is a ReplayMiss; there is no live fallback.
"""

from __future__ import annotations

import contextvars
import hashlib
import json
import os
import random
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


# B-070: agents may catch a miss and carry on; the stage that saw it still fails. The misses of one stage live in a
# ContextVar (like core.llm._usage_var), so another scan or stage never sees them; worker threads started with
# contextvars.copy_context() share the stage's list.
_misses_var: contextvars.ContextVar[list | None] = contextvars.ContextVar("fmea_replay_misses", default=None)
_fault_calls = 0                   # B-070: calls seen by the fault injector


class RecordModeRefused(RuntimeError):
    """FMEA_LLM_MODE=record without the development flag (B-092)."""


RECORD_REFUSED = ("FMEA_LLM_MODE=record stores model replies on disk, and a reply can quote the scanned code. Recordings are "
                  "made for development, from public repositories only. If that is what you are doing, set FMEA_LLM_ALLOW_RECORD=1; "
                  "otherwise unset FMEA_LLM_MODE.")


def check_mode() -> None:
    """Refuse record mode unless the development flag is set. Called at start-up and before any call is recorded."""
    if mode() == "record" and os.environ.get("FMEA_LLM_ALLOW_RECORD", "").strip() != "1":
        raise RecordModeRefused(RECORD_REFUSED)


def mode() -> str:
    return os.environ.get("FMEA_LLM_MODE", "live").strip().lower() or "live"


def _file() -> Path:
    directory = os.environ.get("FMEA_LLM_RECORDING_DIR")
    if not directory:
        raise ReplayMiss("FMEA_LLM_RECORDING_DIR is not set")
    return Path(directory) / "calls.jsonl"


def _reset() -> None:
    global _entries, _fault_calls
    _entries = None
    _fault_calls = 0


def fault_calls() -> int:
    return _fault_calls


def inject_fault(provider_id: str, model: str) -> None:
    """B-070 (ADR-036 point 9): raise a provider-shaped error on the Nth call (FMEA_LLM_FAULT_NTH, comma list) or at a
    rate (FMEA_LLM_FAULT_RATE, seeded by FMEA_LLM_FAULT_SEED). FMEA_LLM_FAULT_KIND picks the error."""
    global _fault_calls
    nth, rate = os.environ.get("FMEA_LLM_FAULT_NTH"), float(os.environ.get("FMEA_LLM_FAULT_RATE") or 0)
    if not nth and not rate:
        return
    with _lock:
        _fault_calls += 1
        n = _fault_calls
    hit = n in {int(x) for x in nth.split(",")} if nth else False
    if not hit and rate:
        hit = random.Random(f"{os.environ.get('FMEA_LLM_FAULT_SEED', '0')}:{n}").random() < rate
    if not hit:
        return
    import httpx
    import openai
    request = httpx.Request("POST", "https://fault.invalid/v1/chat/completions")
    kind = os.environ.get("FMEA_LLM_FAULT_KIND", "server")

    def status(cls, code):
        return cls(f"injected {kind} fault", response=httpx.Response(code, request=request), body=None)
    raise {
        "rate_limit": lambda: status(openai.RateLimitError, 429),
        "server": lambda: status(openai.InternalServerError, 500),
        "auth": lambda: status(openai.AuthenticationError, 401),
        "bad_request": lambda: status(openai.BadRequestError, 400),
        "timeout": lambda: openai.APITimeoutError(request=request),
        "connection": lambda: openai.APIConnectionError(request=request),
    }[kind]()


def begin_stage() -> contextvars.Token:
    return _misses_var.set([])


def end_stage(token: contextvars.Token) -> None:
    _misses_var.reset(token)


def raise_if_missed() -> None:
    """Called when a stage ends normally: a recording miss that an agent swallowed still fails the stage."""
    misses = _misses_var.get()
    if misses:
        raise misses[0]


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
    check_mode()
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
        miss = ReplayMiss(f"No recording for this request in stage '{current_stage()}' (key {key[:12]}). "
                         "The prompt, model or settings changed; make a new recording.")
        misses = _misses_var.get()
        if misses is not None:
            misses.append(miss)
        raise miss
    time.sleep(entry["duration_s"] * float(os.environ.get("FMEA_LLM_REPLAY_SCALE", "0.02")))
    message = SimpleNamespace(content=entry["text"], refusal="refused" if entry["refusal"] else None)
    return SimpleNamespace(
        choices=[SimpleNamespace(finish_reason=entry["finish_reason"], message=message)],
        usage=SimpleNamespace(prompt_tokens=entry["prompt_tokens"], completion_tokens=entry["completion_tokens"]))


STUB_CLIENT = object()      # replay needs no client: `_create` answers from the recording
