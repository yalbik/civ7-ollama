"""The person at the keyboard, for tests: press Start Turn, take safe defaults, end the turn."""

from __future__ import annotations

import time
from typing import Any

from bridge.agent import GameAgent

_SCREEN = """({
  cover: !!document.getElementById('ollama-cover'),
  curtains: document.querySelectorAll('hotseat-curtain').length,
  advisors: document.querySelectorAll('advisor-council-popup, screen-advisor-council, screen-watch-out').length,
  mounted: Array.from(new Set(Array.from(document.querySelectorAll('*')).map((e) => e.tagName)
    .filter((t) => /SCREEN|POPUP|CINEMA|CURTAIN|DIALOG/.test(t)))),
})"""


def screen(agent: GameAgent) -> dict[str, Any]:
    """What the person at the keyboard can see between turns."""
    return agent.link.call(_SCREEN)


def play_human_turn(agent: GameAgent, seat: int = 0) -> None:
    agent.link.call("(document.querySelectorAll('hotseat-curtain').forEach((e) => e.remove()), true)")
    time.sleep(1)
    for _ in range(8):
        for decision in agent.decisions(seat):
            option = next(o for o in decision["options"] if o["key"] == decision["default"])
            agent.execute(seat, option["action"])
            time.sleep(0.4)
        if agent.end_turn(seat)["ok"]:
            return
        agent.unstick(seat)
        time.sleep(1)
    raise RuntimeError(f"stand-in could not end the turn: {agent.status()}")
