from __future__ import annotations

import dataclasses

import pytest

from bridge.config import Config
from bridge.ollama_client import (ModelNotFound, OllamaBadResponse, OllamaClient, OllamaTimeout,
                                  OllamaUnavailable)
from tests.fakes.fake_ollama import MODEL, FakeOllama


def client_for(config: Config, url: str, **changes: object) -> OllamaClient:
    # The fake reports MODEL as installed; pin it so the tests do not depend
    # on which model the local config.json happens to name.
    return OllamaClient(dataclasses.replace(config.ollama, base_url=url, model=MODEL, **changes))  # type: ignore[arg-type]


def test_missing_model_fails_and_lists_what_is_installed(config: Config) -> None:
    with FakeOllama() as fake:
        fake.models = ["someone-else:latest"]
        with pytest.raises(ModelNotFound, match="not installed"):
            client_for(config, fake.url).validate(lambda _m: None)
        assert not fake.requests


def test_unsupported_think_level_uses_model_default_and_warns(config: Config) -> None:
    warnings: list[str] = []
    with FakeOllama() as fake:
        client = client_for(config, fake.url, think="xhigh")
        client.validate(warnings.append)
        client.chat("s", "u", {"type": "object"}, temperature=0.3, timeout=10)
    assert client.think == "medium"
    assert "xhigh" in warnings[0]
    sent = fake.requests[-1]
    assert sent["model"] == MODEL
    assert sent["options"] == {"num_ctx": 262144, "temperature": 0.3}
    assert sent["think"] == "medium"
    assert sent["stream"] is False


def test_malformed_timeout_and_unreachable_are_distinct(config: Config) -> None:
    with FakeOllama() as fake:
        client = client_for(config, fake.url, timeout_seconds=0.5)
        fake.chat_body = b"not json"
        with pytest.raises(OllamaBadResponse):
            client.chat("s", "u", {}, temperature=0, timeout=10)
        fake.chat_body, fake.delay = b"{}", 1.5
        with pytest.raises(OllamaTimeout):
            client.chat("s", "u", {}, temperature=0, timeout=10)
    with pytest.raises(OllamaUnavailable):
        client_for(config, "http://127.0.0.1:9").installed_models()


def test_unlimited_timeout_waits_for_a_slow_model(config: Config) -> None:
    """timeout_seconds 0 means no socket timeout: a slow reply still lands."""
    with FakeOllama() as fake:
        client = client_for(config, fake.url, timeout_seconds=0)
        fake.delay = 1.5
        assert client.chat("s", "u", {}, temperature=0, timeout=None).content == "{}"
        # Even a caller-supplied cap is ignored when the config says unlimited.
        assert client.chat("s", "u", {}, temperature=0, timeout=0.5).content == "{}"


def test_capped_timeout_is_the_minimum_of_caller_and_config(config: Config) -> None:
    with FakeOllama() as fake:
        client = client_for(config, fake.url, timeout_seconds=60)
        fake.delay = 1.5
        with pytest.raises(OllamaTimeout):
            client.chat("s", "u", {}, temperature=0, timeout=0.5)


def test_streaming_forwards_each_chunk_and_keeps_the_stats(config: Config) -> None:
    with FakeOllama() as fake:
        fake.stream_chunks = [
            {"message": {"thinking": "first "}, "done": False},
            {"message": {"thinking": "thought"}, "done": False},
            {"message": {"content": "{"}, "done": False},
            {"message": {"content": "}"}, "done": True, "prompt_eval_count": 12,
             "eval_count": 34, "eval_duration": 2_000_000_000, "prompt_eval_duration": 1_000_000_000},
        ]
        seen: list[tuple[str, str]] = []
        reply = client_for(config, fake.url).chat(
            "s", "u", {}, temperature=0, timeout=10,
            on_chunk=lambda thinking, content: seen.append((thinking, content)))
        assert reply.thinking == "first thought"
        assert reply.content == "{}"
        assert reply.prompt_tokens == 12 and reply.eval_tokens == 34
        assert reply.eval_duration_ns == 2_000_000_000
        assert seen == [("first ", ""), ("thought", ""), ("", "{"), ("", "}")]
        assert fake.requests[-1]["stream"] is True


def test_non_streaming_call_reports_stats_too(config: Config) -> None:
    with FakeOllama() as fake:
        reply = client_for(config, fake.url).chat("s", "u", {}, temperature=0, timeout=10)
        assert reply.prompt_tokens == 12 and reply.eval_tokens == 34
        assert fake.requests[-1]["stream"] is False


def test_xhigh_thinking_level_warns_at_startup(config: Config) -> None:
    warnings: list[str] = []
    with FakeOllama() as fake:
        fake.show["thinking"]["values"] = ["low", "medium", "high", "xhigh"]
        client_for(config, fake.url, think="xhigh").validate(warnings.append)
    assert any("xhigh" in warning and "indefinitely" in warning for warning in warnings)
