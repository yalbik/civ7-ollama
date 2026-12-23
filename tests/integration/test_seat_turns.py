"""Tier 3: the harness launches Civ VII, the bridge plays seat 1, and invariants are checked.

    set CIV7_INTEGRATION=1
    python -m pytest tests/integration -m integration
"""

from __future__ import annotations

import dataclasses
import json
import os
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from bridge.config import load_config
from bridge.main import Bridge, build
from tests.game_harness import GameHarness
from tests.human_standin import play_human_turn, screen

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.environ.get("CIV7_INTEGRATION") != "1", reason="set CIV7_INTEGRATION=1 to drive the game"),
]

ROOT = Path(__file__).resolve().parents[2]

# Record every end-turn the game receives, with what was blocking at that moment.
SPY = """(() => {
  if (globalThis.__turnSpy) return true;
  globalThis.__turnSpy = [];
  const original = GameContext.sendTurnComplete.bind(GameContext);
  GameContext.sendTurnComplete = (...args) => {
    const p = GameContext.localPlayerID;
    globalThis.__turnSpy.push({ player: p, turn: Game.turn, blocking: __ollama.blocking(p), active: Players.get(p).isTurnActive });
    return original(...args);
  };
  return true;
})()"""


@pytest.fixture
def harness() -> Iterator[GameHarness]:
    with GameHarness() as running:  # teardown runs even when the test fails
        running.start_hotseat()
        yield running


def play(bridge: Bridge, seat_turns: int, timeout: float) -> list[dict[str, Any]]:
    """Alternate the stand-in human and the bridge; return what the human saw at each handover."""
    seen: list[dict[str, Any]] = []
    deadline = time.monotonic() + timeout
    while bridge.turns_played < seat_turns:
        assert time.monotonic() < deadline, f"stalled after {bridge.turns_played} turns: {bridge.game.status()}"
        status = bridge.game.status()
        if status["local"] == 0 and status["active"] and not status["sent"]:
            time.sleep(1.5)
            # Sample once, as the turn starts: an ignored end-turn brings the stand-in back for a second go.
            if not seen or seen[-1]["turn"] != status["turn"]:
                seen.append({"turn": status["turn"], **screen(bridge.game)})
            play_human_turn(bridge.game)
            time.sleep(2)
            continue
        bridge.step()
        time.sleep(0.5)
    return seen


def test_seat_plays_ten_turns_safely(harness: GameHarness, tmp_path: Path) -> None:
    config = load_config(ROOT / "config.json")
    config = dataclasses.replace(config, logging=dataclasses.replace(
        config.logging, dir=tmp_path / "logs", state_dir=tmp_path / "state"))
    bridge = build(config, stub=True)
    bridge.game.status()
    bridge.game.link.call(SPY)

    seen = play(bridge, seat_turns=10, timeout=600)

    status = bridge.game.status()
    ends = bridge.game.link.call("globalThis.__turnSpy")
    seat_ends = [e for e in ends if e["player"] == 1]
    assert status["turn"] >= 10
    assert all(e["blocking"] == "NONE" and e["active"] for e in ends), ends
    # Each of the ten turns was ended (a turn the game ignored is sent again).
    assert sorted({e["turn"] for e in seat_ends}) == list(range(1, 11))

    # The person at the keyboard gets exactly one Start Turn curtain, never the model's cover,
    # and no advisor screen is left covering the game.
    for handover in seen[1:]:
        shown = {key: handover[key] for key in ("cover", "curtains", "advisors")}
        assert shown == {"cover": False, "curtains": 1, "advisors": 0}, json.dumps(handover)
    assert screen(bridge.game)["advisors"] == 0

    (log_path,) = (tmp_path / "logs").glob("ollama-1-*.log")
    log = log_path.read_text(encoding="utf-8")
    assert "New plan:" in log and "Thinking:" in log
    assert "found a settlement" in log
    assert "Train " in log or "Build " in log
    assert "move SCOUT" in log or "explore" in log
    assert '"choices"' not in log and '"type"' not in log
    (state,) = (tmp_path / "state").glob("*-seat1.json")
    assert json.loads(state.read_text(encoding="utf-8"))["primary"]
