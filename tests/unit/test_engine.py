"""The full turn loop against a fake game: ladder, caps, gating and safety."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from bridge.config import Config
from bridge.engine import SeatController, SeatLost
from bridge.logger import GameLog
from bridge.ollama_client import OllamaUnavailable, Reply
from bridge.strategy import Strategy, load_strategy, save_strategy
from bridge.stub import StubModel


class FakeGame:
    def __init__(self, snapshot: dict[str, Any], decisions: list[dict[str, Any]]) -> None:
        self._snapshot = snapshot
        self.pending = copy.deepcopy(decisions)
        self.blocking = "CULTURE"
        self.calls: list[str] = []
        self.executed: list[dict[str, Any]] = []
        self.ended = 0
        self.ignored_end_turns = 0
        self.sent = False
        self.local = 1

    def status(self) -> dict[str, Any]:
        return {"local": self.local, "active": True, "blocking": self.blocking, "sent": self.sent,
                "turn": self._snapshot["turn"]}

    def take_seat(self, seat: int, message: str) -> dict[str, Any]:
        return {}

    def set_cover(self, message: str) -> None:
        pass

    def snapshot(self, seat: int) -> dict[str, Any]:
        return copy.deepcopy(self._snapshot)

    def decisions(self, seat: int) -> list[dict[str, Any]]:
        return copy.deepcopy(self.pending)

    def execute(self, seat: int, action: dict[str, Any]) -> dict[str, Any]:
        self.calls.append("execute")
        self.executed.append(action)
        self.pending = [d for d in self.pending if all(o["action"] != action for o in d["options"])]
        if not any(d["kind"] == "civic" for d in self.pending):
            self.blocking = "NONE"
        return {"ok": True, "before": None}

    def verify(self, seat: int, action: dict[str, Any], before: str | None) -> bool | None:
        return None

    def unstick(self, seat: int) -> list[str]:
        self.calls.append("unstick")
        self.blocking = "NONE"
        return ["held a unit in place"]

    def end_turn(self, seat: int) -> dict[str, Any]:
        if self.blocking != "NONE":
            return {"ok": False, "reason": self.blocking}
        self.ended += 1
        if self.ignored_end_turns:
            self.ignored_end_turns -= 1
        else:
            self.sent = True
        return {"ok": True}


class Scripted:
    """Answers with the queued replies, then behaves like the stub."""

    def __init__(self, *replies: str | Exception) -> None:
        self.replies = list(replies)
        self.prompts: list[str] = []

    def chat(self, system: str, user: str, schema: dict[str, Any], *, temperature: float,
             timeout: float) -> Reply:
        self.prompts.append(user)
        if self.replies:
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return Reply(reply, "thinking")
        return StubModel().chat(system, user, schema, temperature=temperature, timeout=timeout)


@pytest.fixture
def controller(config: Config, snapshot: dict[str, Any], decisions: list[dict[str, Any]], tmp_path: Path) -> Any:
    def build(model: Any) -> tuple[SeatController, FakeGame]:
        game = FakeGame(snapshot, decisions)
        seat = SeatController(game, model, config, GameLog(tmp_path, 1), tmp_path / "plan.json",
                              sleep=lambda _s: None)
        return seat, game
    return build


def test_plan_is_formed_saved_and_injected_before_any_action(controller: Any) -> None:
    model = Scripted()
    seat, game = controller(model)
    assert seat.play_turn()
    assert "setting long-term strategy" in model.prompts[0]
    assert "Your plan (fixed until the next review)" in model.prompts[1]
    assert json.loads(seat.state_file.read_text())["primary"] == seat.strategy.primary
    assert game.ended == 1
    log = seat.log.path.read_text(encoding="utf-8")
    assert "New plan:" in log and "Did: ended the turn" in log and '"choices"' not in log


def test_garbage_from_the_model_is_retried_once_then_defaults_end_the_turn(controller: Any) -> None:
    model = Scripted("no", "still no", "nope")
    seat, game = controller(model)
    assert seat.play_turn()
    assert len(model.prompts) <= 3
    assert game.ended == 1
    assert game.executed  # safe defaults were played
    assert not any(a["type"] == "attack" for a in game.executed)


def test_unowned_action_from_a_menu_is_never_executed(controller: Any) -> None:
    seat, game = controller(Scripted())
    for decision in game.pending:
        for option in decision["options"]:
            if "unit" in option["action"]:
                option["action"]["unit"]["owner"] = 0
    assert seat.play_turn()
    assert all("unit" not in action for action in game.executed)


def test_ollama_down_waits_instead_of_ending_the_turn(controller: Any) -> None:
    model = Scripted(OllamaUnavailable("down"), OllamaUnavailable("down"))
    seat, game = controller(model)
    seen: list[int] = []
    seat.sleep = lambda _s: seen.append(game.ended)
    assert seat.play_turn()
    assert seen[:2] == [0, 0]

    seat, game = controller(Scripted(OllamaUnavailable("down")))
    seat.sleep = lambda _s: setattr(game, "local", 0)
    with pytest.raises(SeatLost):
        seat.play_turn()
    assert game.ended == 0 and not game.executed


def test_ignored_end_turn_is_noticed_and_retried(controller: Any) -> None:
    seat, game = controller(Scripted())
    game.ignored_end_turns = 1
    assert seat.play_turn()
    assert game.ended == 2 and game.sent
    log = seat.log.path.read_text(encoding="utf-8")
    assert "did not register" in log and log.count("Did: ended the turn") == 1


def test_plan_from_the_previous_age_survives_the_turn_counter_reset(tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    save_strategy(path, Strategy("science", "culture", "science", "defensive", age="AGE_ANTIQUITY", reviewed_turn=80))
    assert load_strategy(path, {"turn": 2, "age": "AGE_EXPLORATION", "me": {}})


def test_saved_plan_is_restored_after_restart(controller: Any) -> None:
    seat, _ = controller(Scripted())
    seat.play_turn()
    model = Scripted()
    again, _ = controller(model)
    again.play_turn()
    assert "setting long-term strategy" not in model.prompts[0]
    assert "Restored the saved plan" in again.log.path.read_text(encoding="utf-8")
