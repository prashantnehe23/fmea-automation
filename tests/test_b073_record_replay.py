"""B-073: model-call record and replay at `_create` (ADR-036)."""
import json
import os
import socket
import threading
import time
from types import SimpleNamespace

import pytest

from core import budget, llm, llm_replay, providers, settings, telemetry
from memory import db


class FakeClient:
    """A provider that answers from the prompt text and counts the live calls it gets."""
    def __init__(self, delay=0.0):
        self.calls = 0
        self.delay = delay
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.calls += 1
        time.sleep(self.delay)
        prompt = kw["messages"][-1]["content"]
        return SimpleNamespace(
            choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=f"answer:{prompt[-12:]}", refusal=None))],
            usage=SimpleNamespace(prompt_tokens=100 + len(prompt), completion_tokens=40))


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "_DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(settings, "_SETTINGS_PATH", tmp_path / "settings.json")
    for p in providers.PROVIDERS.values():
        monkeypatch.delenv(p["env_var"], raising=False)
    llm._clients.clear()
    settings.set_setting("active_model", "gpt-5.1")
    monkeypatch.setenv("FMEA_LLM_RECORDING_DIR", str(tmp_path / "rec"))
    monkeypatch.setenv("FMEA_LLM_REPLAY_SCALE", "0")
    monkeypatch.delenv("FMEA_LLM_MODE", raising=False)
    yield
    monkeypatch.undo()
    os.environ.pop("FMEA_LLM_MODE", None)       # record() sets it directly
    llm_replay._reset()


def record(prompts, client=None):
    client = client or FakeClient()
    os.environ["FMEA_LLM_MODE"] = "record"
    llm_replay._reset()
    outs = []
    import unittest.mock as m
    with m.patch.object(llm, "_get_client", lambda pid: client):
        for p in prompts:
            outs.append(llm.call_llm(p))
    return outs, client


def replay_env(monkeypatch, scale="0"):
    monkeypatch.setenv("FMEA_LLM_MODE", "replay")
    monkeypatch.setenv("FMEA_LLM_REPLAY_SCALE", scale)
    llm_replay._reset()


PROMPTS = [f"analyse file number {i} please" for i in range(4)]


def test_replay_same_output_network_blocked(monkeypatch):
    recorded, _ = record(PROMPTS)
    replay_env(monkeypatch)
    def no_net(*a, **k):
        raise AssertionError("network used")
    monkeypatch.setattr(socket.socket, "connect", no_net)
    assert [llm.call_llm(p) for p in PROMPTS] == recorded     # no API key set, no network


def test_changed_prompt_fails_naming_stage(monkeypatch):
    record(PROMPTS)
    replay_env(monkeypatch)
    def no_client(*a, **k):
        pytest.fail("live client built")
    monkeypatch.setattr(llm.openai, "OpenAI", no_client)
    with _stage("surveyor"):
        with pytest.raises(llm_replay.ReplayMiss) as e:
            llm.call_llm("a different prompt altogether")
    assert "surveyor" in str(e.value)


def _stage(name):
    from contextlib import contextmanager
    @contextmanager
    def cm():
        tok = telemetry._stage.set(name)
        try:
            yield
        finally:
            telemetry._stage.reset(tok)
    return cm()


def test_replay_order_and_parallel_independent(monkeypatch):
    recorded, _ = record(PROMPTS)
    replay_env(monkeypatch)
    results = {}
    def run(p):
        results[p] = llm.call_llm(p)
    threads = [threading.Thread(target=run, args=(p,)) for p in reversed(PROMPTS)]
    [t.start() for t in threads]; [t.join() for t in threads]
    assert [results[p] for p in PROMPTS] == recorded


def test_usage_and_spend_equal(monkeypatch):
    llm.reset_call_count()
    with budget.spend_limit(100) as t1:
        record(PROMPTS)
        rec_usage, rec_spend = llm.get_token_usage(), t1.spent_usd
    replay_env(monkeypatch)
    llm.reset_call_count()
    with budget.spend_limit(100) as t2:
        for p in PROMPTS:
            llm.call_llm(p)
        assert llm.get_token_usage() == rec_usage and t2.spent_usd == rec_spend > 0


def test_replay_duration_follows_scale(monkeypatch, tmp_path):
    """The replay asks to wait recorded duration x scale (checked on the sleep it asks for, not on the wall clock, which a
    loaded runner stretches). That the replay really waits is proven by the sleep being asked for at all."""
    record(["slow one please"], FakeClient(delay=0.05))
    recording = tmp_path / "rec" / "calls.jsonl"
    entry = json.loads(recording.read_text().splitlines()[0])
    assert entry["duration_s"] >= 0.05                     # the recording kept the call's real duration (a lower bound only)
    entry["duration_s"] = 0.5                              # a known recorded duration, so the arithmetic is exact
    recording.write_text(json.dumps(entry) + "\n")
    replay_env(monkeypatch, scale="0.5")
    asked = []
    monkeypatch.setattr(llm_replay, "time", SimpleNamespace(sleep=asked.append))
    llm.call_llm("slow one please")
    assert len(asked) == 1 and asked[0] == pytest.approx(0.25, abs=1e-9)


def test_recording_has_no_secret_prompt_or_key(tmp_path):
    secret = "sk-PLANTED-SECRET-123"
    providers.set_api_key("openai", secret)
    record([f"source code with password = '{secret}' and def private_fn(): ..."])
    text = "".join(f.read_text() for f in (tmp_path / "rec").rglob("*"))
    assert text and secret not in text and "private_fn" not in text and "password" not in text
    entry = json.loads(text.splitlines()[0])
    assert {"key", "stage", "model", "text", "finish_reason", "prompt_tokens", "completion_tokens", "duration_s", "v"} <= set(entry)


def test_live_mode_unchanged(monkeypatch, tmp_path):
    client = FakeClient()
    monkeypatch.setattr(llm, "_get_client", lambda pid: client)
    assert llm.call_llm("hello there") .startswith("answer:") and client.calls == 1
    assert not (tmp_path / "rec").exists()


def test_fetch_pinned_repo_uses_pinned_sha(tmp_path):
    import io, sys, tarfile
    sys.path.insert(0, "scripts")
    import fetch_pinned_repo as f
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        info = tarfile.TarInfo("age-x/main.go"); info.size = 2
        tar.addfile(info, io.BytesIO(b"hi"))
    urls = []
    f.fetch(tmp_path / "s", fetcher=lambda u: urls.append(u) or buf.getvalue())
    assert urls == ["https://codeload.github.com/FiloSottile/age/tar.gz/27282b6f4feedd127d810e21e119d1ca61fcbadb"]
    assert (tmp_path / "s" / "age-x" / "main.go").read_text() == "hi"
