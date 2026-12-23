from __future__ import annotations

import dataclasses

import pytest

from bridge.config import Config
from bridge.ollama_client import (ModelNotFound, OllamaBadResponse, OllamaClient, OllamaTimeout,
                                  OllamaUnavailable)
from tests.fakes.fake_ollama import MODEL, FakeOllama


def client_for(config: Config, url: str, **changes: object) -> OllamaClient:
    return OllamaClient(dataclasses.replace(config.ollama, base_url=url, **changes))  # type: ignore[arg-type]


def test_missing_model_fails_and_lists_what_is_installed(config: Config) -> None:
    with FakeOllama() as fake:
        fake.models = ["qwen4:35b-a3b"]
        with pytest.raises(ModelNotFound, match="qwen4:35b-a3b"):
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
