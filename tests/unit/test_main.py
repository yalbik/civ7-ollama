"""Bridge.run resilience: an unexpected error in one poll must not kill the bridge."""

from __future__ import annotations

from pathlib import Path

import pytest

from bridge.config import Config
from bridge.main import Bridge


@pytest.fixture
def bare_bridge(config: Config, tmp_path: Path) -> Bridge:
    bridge = Bridge.__new__(Bridge)
    bridge.config = config
    bridge.game = object()  # type: ignore[assignment]
    bridge.controller = None
    bridge.menu = None
    bridge.game_id = None
    bridge.last_turn = 0
    bridge.age = None
    bridge.victory = None
    bridge.turns_played = 0
    bridge.defeated = False
    bridge._notice = ""
    bridge.stub = True
    bridge.config_path = None
    bridge.model = None  # type: ignore[assignment]
    bridge.model_name = "stub"
    bridge.think = False
    bridge.warnings = []
    return bridge


def test_unexpected_error_in_a_poll_does_not_kill_the_bridge(
        bare_bridge: Bridge, monkeypatch: pytest.MonkeyPatch) -> None:
    polls = {"n": 0}

    def step() -> None:
        polls["n"] += 1
        if polls["n"] <= 2:
            raise RuntimeError("boom")
        bare_bridge.turns_played = 1

    monkeypatch.setattr(bare_bridge, "step", step)
    monkeypatch.setattr("bridge.main.time.sleep", lambda _s: None)
    bare_bridge.run(max_turns=1)
    assert polls["n"] == 3
