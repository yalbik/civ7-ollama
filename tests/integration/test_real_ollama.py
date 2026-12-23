"""Tier 4: three real turns with the configured Ollama model. Invariants only; not a merge gate.

    set CIV7_INTEGRATION=1
    set CIV7_REAL_OLLAMA=1
    python -m pytest tests/integration/test_real_ollama.py
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import urllib.request
from pathlib import Path

import pytest

from bridge.config import load_config
from bridge.main import build
from tests.game_harness import GameHarness
from tests.integration.test_seat_turns import ROOT, harness, play

__all__ = ["harness"]

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("CIV7_INTEGRATION") != "1" or os.environ.get("CIV7_REAL_OLLAMA") != "1",
        reason="set CIV7_INTEGRATION=1 and CIV7_REAL_OLLAMA=1",
    ),
]


def test_real_model_plays_three_turns(harness: GameHarness, tmp_path: Path) -> None:
    config = load_config(ROOT / "config.json")
    config = dataclasses.replace(config, logging=dataclasses.replace(
        config.logging, dir=tmp_path / "logs", state_dir=tmp_path / "state", log_raw_json=True))
    bridge = build(config, stub=False)

    play(bridge, seat_turns=3, timeout=3 * config.game.max_turn_seconds)

    with urllib.request.urlopen(config.ollama.base_url + "/api/ps", timeout=30) as response:
        (loaded,) = [m for m in json.load(response)["models"] if m["name"] == config.ollama.model]
    assert loaded["context_length"] == config.ollama.num_ctx
    assert loaded["size_vram"] > 0

    (log_path,) = (tmp_path / "logs").glob("ollama-1-*.log")
    log = log_path.read_text(encoding="utf-8")
    assert "Thinking:" in log and "Stub model" not in log
    assert "New plan:" in log
    assert "Did: ended the turn" in log
    assert not re.search(r'"(choices|primary|scores)"\s*:', log)  # no drafted or raw answers
    assert "the model gave no usable plan" not in log
    assert "no usable answer from the model" not in log
