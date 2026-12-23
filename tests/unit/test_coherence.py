from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from bridge.coherence import check_choices, check_strategy
from bridge.strategy import Strategy

SNAPSHOT = {"me": {"leaderTraits": ["leader attribute scientific"], "civTraits": ["attribute economic"]}}
PLAN = Strategy(primary="science", fallback="economic", legacy_path="science", war_stance="defensive",
                tech_priorities=["Writing"])


@pytest.mark.parametrize(("primary", "legacy"), [("science", "culture"), ("economic", "science")])
def test_legacy_path_must_serve_the_primary_victory(primary: str, legacy: str) -> None:
    proposal = replace(PLAN, primary=primary, fallback="military", legacy_path=legacy)
    assert any("does not serve" in v for v in check_strategy(proposal, SNAPSHOT))


def test_victory_needs_an_engine_and_score_is_never_primary() -> None:
    assert check_strategy(PLAN, SNAPSHOT) == []
    culture = replace(PLAN, primary="culture", legacy_path="culture")
    assert any("supports a culture victory" in v for v in check_strategy(culture, SNAPSHOT))
    assert any("Score" in v for v in check_strategy(replace(PLAN, primary="score"), SNAPSHOT))


def decision(kind: str, subject: str, *options: tuple[str, list[str]], **extra: Any) -> dict[str, Any]:
    return {"key": "d", "kind": kind, "subject": subject, "default": "o1",
            "options": [{"key": f"o{i}", "label": label, "tags": tags, **extra}
                        for i, (label, tags) in enumerate(options, 1)]}


@pytest.mark.parametrize(("item", "facts", "expected"), [
    (("Build Pyramids (wonder, 20 turns)", ["wonder"]), {}, "wonder"),
    (("Train Settler (settler, 8 turns)", ["settler"]), {"settlement_room": 0}, "cap"),
    (("Train Scout (civilian, 3 turns)", ["civilian"]), {"threatened_cities": ["Pella"], "military_units": 0},
     "defender"),
])
def test_production_that_contradicts_the_plan(item: tuple[str, list[str]], facts: dict[str, Any],
                                              expected: str) -> None:
    build = decision("production", "Pella has nothing to build", item, ("Train Warrior (military)", ["military"]))
    assert expected in check_choices([build], {"d": "o1"}, PLAN, facts)["d"]
    assert check_choices([build], {"d": "o2"}, PLAN, facts) == {}


@pytest.mark.parametrize(("stance", "tags", "expected"), [
    ("defensive", ["war", "formal"], "defensive"),
    ("opportunistic", ["war", "surprise"], "surprise"),
    ("opportunistic", ["war", "formal"], None),
    ("aggressive", ["war", "surprise"], None),
])
def test_war_must_match_the_plan_stance(stance: str, tags: list[str], expected: str | None) -> None:
    war = decision("war", "War and peace", ("Keep current relations", ["keep"]), ("Declare war", tags))
    problems = check_choices([war], {"d": "o2"}, replace(PLAN, war_stance=stance), {})
    assert (expected is None and problems == {}) or (expected is not None and expected in problems["d"])


def test_research_queue_and_suicide_attacks_are_enforced() -> None:
    tech = decision("tech", "Choose", ("Sailing (5 turns)", []), ("Writing (9 turns)", []))
    assert "Writing" in check_choices([tech], {"d": "o1"}, PLAN, {})["d"]
    assert check_choices([tech], {"d": "o2"}, PLAN, {}) == {}

    attack = decision("unit", "WARRIOR", ("ATTACK", ["attack"]), ("Rest", ["heal"]), hp=20, targetHp=90)
    assert "suicide" in check_choices([attack], {"d": "o1"}, PLAN, {})["d"]
