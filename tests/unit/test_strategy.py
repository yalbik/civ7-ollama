from __future__ import annotations

import json
from pathlib import Path

import pytest

from bridge.strategy import (Strategy, Task, divergence_repeated, load_history, load_strategy,
                             review_due, save_history, save_strategy)


def test_task_chain_round_trips_and_keeps_ids(tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    strategy = Strategy(primary="economic", fallback="military", triumph_focus="economic",
                        war_stance="defensive",
                        next_tasks=[Task("t1", "Grow Gao onto the navigable-river tile", due_turn=12),
                                    Task("t2", "Train a settler in Gao", blocked=True)])
    save_strategy(path, strategy)
    loaded = load_strategy(path, {"turn": 12, "age": "AGE_ANTIQUITY", "me": {"civType": None}})
    assert loaded is not None and loaded.next_tasks == strategy.next_tasks
    assert "due turn 12" in loaded.next_tasks[0].describe() and "blocked" in loaded.next_tasks[1].describe()


def test_from_dict_migrates_pre_1_4_0_saved_plans() -> None:
    strategy = Strategy.from_dict({
        "primary": "science", "fallback": "economic", "legacy_path": "science",
        "war_stance": "defensive", "legacy_justification": "old wording",
    })
    assert strategy.triumph_focus == "science"
    assert strategy.focus_justification == "old wording"
    with pytest.raises(ValueError, match="Triumph focus"):
        Strategy.from_dict({"primary": "science", "fallback": "economic",
                            "triumph_focus": "legacy", "war_stance": "defensive"})


def test_from_dict_drops_malformed_tasks() -> None:
    strategy = Strategy.from_dict({
        "primary": "science", "fallback": "economic", "triumph_focus": "science", "war_stance": "defensive",
        "next_tasks": [{"id": "t1", "text": "Finish the library in Pārsa"}, "junk", {"text": "x"},
                       {"id": "t3", "text": "Research Writing before Sailing", "due_turn": "soon"}],
    })
    assert [t.id for t in strategy.next_tasks] == ["t1", "t3"]
    assert strategy.next_tasks[1].due_turn is None


def test_campaign_plan_targets_and_done_research_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    strategy = Strategy(primary="military", fallback="economic", triumph_focus="military",
                        war_stance="opportunistic", campaign_plan="Settle the silk corridor.",
                        settlement_targets=[{"tile": "(73,30)", "reason": "SILK and rice, well spread"},
                                            {"tile": "", "reason": "no"}],
                        done_research=["Animal Husbandry"])
    save_strategy(path, strategy)
    loaded = load_strategy(path, {"turn": 5, "age": "AGE_ANTIQUITY", "me": {"civType": None}})
    assert loaded is not None
    assert loaded.campaign_plan == "Settle the silk corridor."
    assert loaded.settlement_targets == [{"tile": "(73,30)", "reason": "SILK and rice, well spread"}]
    assert loaded.done_research == ["Animal Husbandry"]


def test_history_survives_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "plan.history.json"
    save_history(path, ["T8: grew Pārsa onto (44,24)", "T9: moved a scout"])
    assert load_history(path) == ["T8: grew Pārsa onto (44,24)", "T9: moved a scout"]
    assert load_history(tmp_path / "missing.json") == []


def test_repeated_divergence_forces_an_early_review() -> None:
    strategy = Strategy("science", "economic", "science", "defensive", age="AGE_ANTIQUITY", reviewed_turn=41)
    snapshot = {"turn": 44, "age": "AGE_ANTIQUITY", "cities": [], "me": {"civType": ""}}
    assert review_due(strategy, snapshot, 10, ["research drifted", "research drifted", "research drifted"])
    assert not review_due(strategy, snapshot, 10, ["research drifted", "research drifted"])
    assert divergence_repeated(["a", "b", "a"]) is None
    assert divergence_repeated(["x", "x", "x"], repeats=3) == "x"
