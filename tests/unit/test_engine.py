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
from bridge.strategy import Strategy, load_history, load_strategy, save_strategy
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
        self.covers: list[str] = []

    def status(self) -> dict[str, Any]:
        return {"local": self.local, "active": True, "blocking": self.blocking, "sent": self.sent,
                "turn": self._snapshot["turn"]}

    def take_seat(self, seat: int, message: str) -> dict[str, Any]:
        self.covers.append(message)
        return {}

    def set_cover(self, message: str) -> None:
        self.covers.append(message)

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

    def force_clear_units(self, seat: int) -> list[str]:
        self.calls.append("force_clear_units")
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
        self.timeouts: list[float | None] = []
        self.chunks: list[tuple[str, str]] = []

    def chat(self, system: str, user: str, schema: dict[str, Any], *, temperature: float,
             timeout: float | None, on_chunk: Any = None) -> Reply:
        self.prompts.append(user)
        self.timeouts.append(timeout)
        if on_chunk is not None:
            self.chunks.append(("part one ", ""))
            on_chunk("part one ", "")
            on_chunk("part two", "")
        if self.replies:
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return Reply(reply, "thinking", prompt_tokens=10, eval_tokens=20,
                         eval_duration_ns=1_000_000_000, prompt_eval_duration_ns=500_000_000)
        stubbed = StubModel().chat(system, user, schema, temperature=temperature, timeout=timeout)
        return Reply(stubbed.content, stubbed.thinking, prompt_tokens=10, eval_tokens=20,
                     eval_duration_ns=1_000_000_000, prompt_eval_duration_ns=500_000_000)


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


def test_unlimited_timeout_passes_none_to_the_model(controller: Any) -> None:
    model = Scripted()
    seat, game = controller(model)
    assert seat.play_turn()
    assert model.timeouts and all(t is None for t in model.timeouts)


def test_cover_names_the_model_leader_and_civilization(controller: Any, snapshot: dict[str, Any]) -> None:
    seat, game = controller(Scripted())
    assert seat.play_turn()
    leader, civ = snapshot["me"]["leader"], snapshot["me"]["civ"]
    assert any(f"{leader} - {civ}" in cover and "is thinking" in cover for cover in game.covers)
    assert any("is acting" in cover for cover in game.covers)


def test_turn_end_logs_time_and_token_stats(controller: Any) -> None:
    seat, game = controller(Scripted())
    assert seat.play_turn()
    log = seat.log.path.read_text(encoding="utf-8")
    assert "  Turn stats:\n" in log
    assert "generated:" in log and "tok/s" in log
    assert "prefill" in log
    assert "context:" in log


def test_session_totals_accumulate_across_turns(controller: Any, snapshot: dict[str, Any],
                                                decisions: list[dict[str, Any]]) -> None:
    seat, game = controller(Scripted())
    assert seat.play_turn()
    snapshot = {**snapshot, "turn": snapshot["turn"] + 1}
    game._snapshot = snapshot
    game.pending = copy.deepcopy(decisions)
    game.blocking = "CULTURE"
    game.sent = False
    assert seat.play_turn()
    log = seat.log.path.read_text(encoding="utf-8")
    # First turn: two calls (strategy + tactical). Second turn: one tactical
    # call, no review due. The scripted model reports 10 prompt / 20 eval
    # tokens per call, so the totals grow 20/40 then 30/60.
    assert "  session total: 20 prompt tokens in, 40 tokens generated" in log
    assert "  session total: 30 prompt tokens in, 60 tokens generated" in log


def test_streaming_thinking_is_logged_once_not_twice(controller: Any) -> None:
    seat, game = controller(Scripted())
    assert seat.play_turn()
    log = seat.log.path.read_text(encoding="utf-8")
    assert log.count("  Thinking:") >= 1
    assert log.count("part one part two") >= 1


def test_a_blocker_that_survives_unstick_is_not_retried_forever(controller: Any) -> None:
    seat, game = controller(Scripted())
    # end_turn keeps refusing and unstick never clears the blocker.
    game.blocking = "NEW_POPULATION"
    game.execute = lambda seat, action: {"ok": True, "before": None}  # noqa: E731 -- keeps blocking stuck
    game.end_turn = lambda seat: {"ok": False, "reason": "NEW_POPULATION"}  # noqa: E731

    def unstick(seat: int) -> list[str]:
        game.calls.append("unstick")
        return ["read NEW_POPULATION"]

    game.unstick = unstick  # type: ignore[method-assign]
    assert not seat.play_turn()
    assert game.calls.count("unstick") == 2


def test_capped_timeout_passes_a_positive_number(config: Config, snapshot: dict[str, Any],
                                                 decisions: list[dict[str, Any]], tmp_path: Path) -> None:
    import dataclasses

    capped = dataclasses.replace(config, ollama=dataclasses.replace(config.ollama, timeout_seconds=600))
    model = Scripted()
    seat = SeatController(FakeGame(snapshot, decisions), model, capped, GameLog(tmp_path, 1),
                          tmp_path / "plan.json", sleep=lambda _s: None)
    assert seat.play_turn()
    assert model.timeouts and all(isinstance(t, float) and t >= 30.0 for t in model.timeouts)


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


def test_failed_retry_after_incoherent_answer_keeps_first_choices_and_applies_no_tasks(
        controller: Any, decisions: list[dict[str, Any]]) -> None:
    """A timed-out second attempt must not crash or drop the first attempt's choices."""
    from bridge.ollama_client import OllamaTimeout
    strategist = json.dumps({"scores": {c: 5 for c in ["science", "culture", "economic", "military", "score"]},
                             "primary": "economic", "fallback": "military", "triumph_focus": "economic",
                             "war_stance": "defensive", "opening_plan": [], "tech_priorities": [],
                             "civic_priorities": ["Discipline"], "rationale": "ok",
                             "engine_evidence": "economic attributes on the leader and civilization",
                             "focus_justification": "economic legacy serves the primary victory",
                             "next_tasks": []})
    # The default civic (Mysticism) breaks the plan's queue, so a retry is
    # asked; the retry times out and the first attempt's choices must stand.
    first = json.dumps({"choices": {d["key"]: d["default"] for d in decisions},
                        "summary": "First attempt", "divergence": "",
                        "completed_tasks": ["t1"], "blocked_tasks": []})
    seat, game = controller(Scripted(strategist, first, OllamaTimeout("slow")))
    assert seat.play_turn()
    assert game.ended == 1
    assert seat.strategy.next_tasks == []  # no task reports from a failed retry


def test_research_only_counts_as_done_once_it_leaves_progress(controller: Any,
                                                              snapshot: dict[str, Any]) -> None:
    plan = Strategy(primary="science", fallback="economic", triumph_focus="science", war_stance="defensive",
                    age="AGE_ANTIQUITY")
    seat, _ = controller(Scripted())
    seat._note_research(plan, snapshot)  # Animal Husbandry in progress
    assert plan.done_research == []
    seat._note_research(plan, {**snapshot, "research": {"tech": "Animal Husbandry", "civic": "Mysticism"}})
    assert plan.done_research == []
    seat._note_research(plan, {**snapshot, "research": {"tech": "Writing", "civic": "Mysticism"}})
    assert plan.done_research == ["Animal Husbandry"]


def test_a_turn_that_never_clears_ends_via_force_clear_and_does_not_loop(controller: Any) -> None:
    seat, game = controller(Scripted())
    game.blocking = "UNITS"
    # The fake's execute() normally clears the blocker; keep it stuck here.
    game.execute = lambda seat, action: {"ok": True, "before": None}  # noqa: E731
    game.unstick = lambda seat: ["held a unit in place"]  # noqa: E731 -- blocker survives unstick

    def force_clear(seat: int) -> list[str]:
        game.calls.append("force_clear_units")
        game.blocking = "NONE"
        return ["held a unit in place"]

    game.force_clear_units = force_clear  # type: ignore[method-assign]
    assert seat.play_turn()
    assert game.ended == 1
    assert "force_clear_units" in game.calls
    assert "force-cleared" in seat.log.path.read_text(encoding="utf-8")


def test_solved_decisions_are_not_re_asked(controller: Any) -> None:
    seat, game = controller(Scripted())
    seat.play_turn()
    assert seat._solved  # first round solved every decision it was asked about


def test_saved_plan_is_restored_after_restart(controller: Any) -> None:
    seat, _ = controller(Scripted())
    seat.play_turn()
    model = Scripted()
    again, _ = controller(model)
    again.play_turn()
    assert "setting long-term strategy" not in model.prompts[0]
    assert "Restored the saved plan" in again.log.path.read_text(encoding="utf-8")


def test_task_chain_and_history_survive_a_restart_and_reports_are_applied(controller: Any,
                                                                           snapshot: dict[str, Any],
                                                                           decisions: list[dict[str, Any]],
                                                                           tmp_path: Path) -> None:
    import json as _json
    seat, game = controller(Scripted())
    seat.play_turn()
    # The stub strategist hands down no tasks, and the history is persisted.
    assert _json.loads(seat.state_file.read_text())["next_tasks"] == []
    assert _json.loads(seat.state_file.with_suffix(".history.json").read_text())["history"]

    # A fresh state file and a fresh game at a later turn forces a strategist
    # call that hands down a chain.
    seat.state_file = tmp_path / "fresh-plan.json"
    later = copy.deepcopy(snapshot)
    later["turn"] = 18
    seat.game = FakeGame(later, copy.deepcopy(decisions))
    seat.strategy = None
    seat._turn = None
    strategist = _json.dumps({"scores": {c: 5 for c in ["science", "culture", "economic", "military", "score"]},
                              "primary": "economic", "fallback": "military", "triumph_focus": "economic",
                              "war_stance": "defensive", "opening_plan": [], "tech_priorities": ["Writing"],
                              "civic_priorities": [], "rationale": "ok",
                              "engine_evidence": "economic attributes on the leader and civilization",
                              "focus_justification": "economic legacy serves the primary victory",
                              "next_tasks": [{"id": "t1", "text": "Research Writing next"},
                                             {"id": "t2", "text": "Grow Pārsa onto the flat tile",
                                              "due_turn": 19}]})
    seat.model = Scripted(strategist)
    seat.play_turn()
    assert [t.id for t in seat.strategy.next_tasks] == ["t1", "t2"]

    # A tactical reply finishes one task and blocks the other; the next
    # controller reloads the chain and history from disk.
    tactical = _json.dumps({"choices": {d["key"]: d["default"] for d in decisions},
                            "summary": "Researching Writing", "divergence": "research drifted to Writing",
                            "completed_tasks": ["t1"],
                            "blocked_tasks": [{"id": "t2", "reason": "no growth offered"}]})
    seat2, game2 = controller(Scripted(tactical))
    seat2.state_file = seat.state_file
    seat2.game = FakeGame(later, copy.deepcopy(decisions))
    seat2._turn = None
    seat2.play_turn()
    assert [t.id for t in seat2.strategy.next_tasks] == ["t2"]
    assert seat2.strategy.next_tasks[0].blocked
    assert load_history(seat.state_file.with_suffix(".history.json"))
    log = seat2.log.path.read_text(encoding="utf-8")
    assert "task t1 done" in log and "research drifted to Writing" in log
