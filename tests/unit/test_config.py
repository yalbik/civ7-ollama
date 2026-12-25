from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from bridge.config import ConfigError, parse_config


@pytest.mark.parametrize(("section", "key", "value", "message"), [
    ("ollama", "num_ctx", "big", "ollama.num_ctx"),
    ("ollama", "think", "maximum", "ollama.think"),
    ("ollama", "base_url", "http://10.0.0.5:11434", "ollama.base_url"),
    ("ollama", "timeout_seconds", -1, "ollama.timeout_seconds"),
    ("game", "seat", True, "game.seat"),
    ("game", "personality", "bold", "unknown key 'game.personality'"),
])
def test_bad_values_are_reported_by_key(config_data: dict[str, Any], tmp_path: Path, section: str, key: str,
                                        value: Any, message: str) -> None:
    config_data[section][key] = value
    with pytest.raises(ConfigError, match=message):
        parse_config(config_data, tmp_path)


def test_missing_key_is_named(config_data: dict[str, Any], tmp_path: Path) -> None:
    del config_data["bridge"]["poll_seconds"]
    with pytest.raises(ConfigError, match="bridge.poll_seconds"):
        parse_config(config_data, tmp_path)


def test_zero_timeout_means_unlimited(config_data: dict[str, Any], tmp_path: Path) -> None:
    config_data["ollama"]["timeout_seconds"] = 0
    assert parse_config(config_data, tmp_path).ollama.timeout_seconds == 0
