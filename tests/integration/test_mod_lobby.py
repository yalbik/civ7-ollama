"""Tier 3: the mod's hotseat lobby panel, from no helper to a played game.

Needs Ollama running (the panel lists its installed models); no model is loaded.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from bridge.config import load_config
from bridge.main import Bridge, build
from tests.game_harness import GameHarness, app_data_folder, tree_hashes
from tests.integration.test_seat_turns import ROOT, play

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.environ.get("CIV7_INTEGRATION") != "1", reason="set CIV7_INTEGRATION=1 to drive the game"),
]

MOD = ROOT / "mod" / "ollama-opponent"


@pytest.fixture
def lobby() -> Iterator[GameHarness]:
    installed = app_data_folder() / "Mods" / MOD.name
    before = (installed.exists(), tree_hashes(installed))
    with GameHarness(mod_source=MOD) as harness:
        harness.host_lobby()
        yield harness
    assert (installed.exists(), tree_hashes(installed)) == before, "the harness left the mod folder changed"


def js(bridge: Bridge, expression: str) -> Any:
    return bridge.game.link.call(expression)


def select(bridge: Bridge, dropdown: str, index: int) -> None:
    js(bridge, f"(document.getElementById('{dropdown}').component.onItemSelected({index}), true)")


def items(bridge: Bridge, dropdown: str) -> list[str]:
    raw = js(bridge, f"document.getElementById('{dropdown}')?.getAttribute('dropdown-items') ?? '[]'")
    return [item["label"] for item in json.loads(raw)]


def step_until(bridge: Bridge, condition: Callable[[], bool], what: str) -> None:
    deadline = time.monotonic() + 30
    while not condition():
        assert time.monotonic() < deadline, f"timed out waiting for {what}"
        bridge.step()
        time.sleep(0.5)


def test_lobby_panel_chooses_the_opponent_and_model(lobby: GameHarness, tmp_path: Path) -> None:
    config_path = tmp_path / "config.json"
    shutil.copy(ROOT / "config.json", config_path)
    bridge = build(load_config(config_path), stub=True, config_path=config_path)
    original = load_config(config_path).ollama.model
    human = "Configuration.getPlayer(1).isHuman"
    lobby.wait_for("!!document.getElementById('ollama-controller')?.component", 30, "the lobby panel")

    # Without the helper the seat stays with the game's AI.
    select(bridge, "ollama-controller", 1)
    time.sleep(1)
    assert js(bridge, human) is False

    step_until(bridge, lambda: original in items(bridge, "ollama-model"), "the model list")
    select(bridge, "ollama-controller", 1)
    step_until(bridge, lambda: js(bridge, human) is True, "player 2 to become the Ollama seat")

    models = items(bridge, "ollama-model")
    other = next(i for i, name in enumerate(models) if name != original)
    select(bridge, "ollama-model", other)
    step_until(bridge, lambda: load_config(config_path).ollama.model == models[other], "the choice to be saved")
    assert json.loads((tmp_path / "config.json.bak").read_text(encoding="utf-8"))["ollama"]["model"] == original

    # Let the panel re-read the saved choice. The helper keeps running meanwhile, as in real play;
    # without it the panel treats it as gone after a few seconds.
    settled = time.monotonic() + 3.5
    step_until(bridge, lambda: time.monotonic() > settled, "the panel to settle")
    select(bridge, "ollama-model", models.index(original))
    step_until(bridge, lambda: load_config(config_path).ollama.model == original, "the model to be restored")

    lobby.begin_game()
    play(bridge, seat_turns=2, timeout=240)
    (log_path,) = (tmp_path / "logs").glob("ollama-1-*.log")
    assert "Did: ended the turn" in log_path.read_text(encoding="utf-8")
