from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from bridge.coherence import check_choices, check_strategy
from bridge.strategy import Strategy

SNAPSHOT = {"me": {"leaderTraits": ["leader attribute scientific"], "civTraits": ["attribute economic"]}}
PLAN = Strategy(primary="science", fallback="economic", triumph_focus="science", war_stance="defensive",
                tech_priorities=["Writing"])


@pytest.mark.parametrize(("primary", "focus"), [("science", "culture"), ("economic", "science")])
def test_triumph_focus_must_serve_the_primary_victory(primary: str, focus: str) -> None:
    proposal = replace(PLAN, primary=primary, fallback="military", triumph_focus=focus)
    assert any("does not serve" in v for v in check_strategy(proposal, SNAPSHOT))
    justified = replace(proposal, focus_justification="Dedication unlocks outweigh alignment this Age")
    assert check_strategy(justified, SNAPSHOT) == []


def test_victory_needs_an_engine_and_score_is_never_primary() -> None:
    assert check_strategy(PLAN, SNAPSHOT) == []
    culture = replace(PLAN, primary="culture", triumph_focus="culture")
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


def test_growth_prefers_rivers_resources_and_flat_tiles_over_bad_terrain() -> None:
    growth = decision("population", "Pārsa grew and must place population",
                      ("Grow onto (44,24) RAINFOREST building Woodcutter", []),
                      ("Grow onto (44,25) NAVIGABLE_RIVER building Fishing Boat", ["resource"]),
                      ("Grow onto (44,26) FLAT building Farm", []))
    assert "NAVIGABLE_RIVER" in check_choices([growth], {"d": "o1"}, PLAN, {})["d"]
    assert check_choices([growth], {"d": "o2"}, PLAN, {}) == {}
    assert "NAVIGABLE_RIVER" in check_choices([growth], {"d": "o3"}, PLAN, {})["d"]

    specialists = decision("population", "Pārsa grew and must place population",
                           ("Add a specialist at (44,24) FLAT", ["specialist"]),
                           ("Grow onto (44,25) FLAT building Farm", []))
    assert "growth tile" in check_choices([specialists], {"d": "o1"}, PLAN, {})["d"]
    assert check_choices([specialists], {"d": "o2"}, PLAN, {}) == {}


def test_founding_requires_recommended_or_a_march_and_room() -> None:
    founding = decision("unit", "SETTLER at (40,20), 2 moves",
                        ("Found a settlement here (40,20)", ["found"]),
                        ("March toward recommended site (42,20), 2 tiles away", ["march"]))
    assert "march" in check_choices([founding], {"d": "o1"}, PLAN, {"settlement_room": 2})["d"]
    assert check_choices([founding], {"d": "o2"}, PLAN, {"settlement_room": 2}) == {}
    assert "cap" in check_choices([founding], {"d": "o1"}, PLAN, {"settlement_room": 0})["d"]


def test_open_room_and_no_founder_forces_a_settler() -> None:
    build = decision("production", "Pārsa has nothing to build",
                     ("Train Warrior (military)", ["military"]), ("Train Settler (settler)", ["settler"]))
    assert "settler" in check_choices([build], {"d": "o1"}, PLAN, {"settlement_room": 3, "founders": 0})["d"]
    assert check_choices([build], {"d": "o2"}, PLAN, {"settlement_room": 3, "founders": 0}) == {}
    assert check_choices([build], {"d": "o1"}, PLAN, {"settlement_room": 3, "founders": 1}) == {}


def test_a_founder_must_move_or_found() -> None:
    settler = decision("unit", "SETTLER at (68,24), 2 moves",
                       ("Do nothing this turn", ["skip"]),
                       ("Move to (69,24) FLAT; 3 unexplored tiles nearby", ["move"]))
    assert "must move" in check_choices([settler], {"d": "o1"}, PLAN, {})["d"]
    assert check_choices([settler], {"d": "o2"}, PLAN, {}) == {}


def test_town_focus_stays_on_growing() -> None:
    focus = decision("town_focus", "Choose a focus for the town of Pārsa",
                     ("Keep growing", ["growth"]), ("Build a district", ["project"]))
    assert "Keep growing" in check_choices([focus], {"d": "o2"}, PLAN, {})["d"]
    assert check_choices([focus], {"d": "o1"}, PLAN, {}) == {}


def test_research_queue_and_suicide_attacks_are_enforced() -> None:
    tech = decision("tech", "Choose", ("Sailing (5 turns)", []), ("Writing (9 turns)", []))
    assert "Writing" in check_choices([tech], {"d": "o1"}, PLAN, {})["d"]
    assert check_choices([tech], {"d": "o2"}, PLAN, {}) == {}

    attack = decision("unit", "WARRIOR", ("ATTACK", ["attack"]), ("Rest", ["heal"]), hp=20, targetHp=90)
    assert "suicide" in check_choices([attack], {"d": "o1"}, PLAN, {})["d"]


def test_favorable_attack_must_be_taken_in_wartime() -> None:
    attack = decision("unit", "WARRIOR", ("ATTACK", ["attack"]), ("Fortify here and defend", ["fortify"]),
                      hp=100, targetHp=27)
    assert "favorable" in check_choices([attack], {"d": "o2"}, PLAN, {"wars": ["Silla"]})["d"]
    assert check_choices([attack], {"d": "o1"}, PLAN, {"wars": ["Silla"]}) == {}
    # Not at war: holding position is fine.
    assert check_choices([attack], {"d": "o2"}, PLAN, {}) == {}


def test_military_unit_must_not_idle_in_wartime() -> None:
    idle = decision("unit", "WARRIOR", ("Do nothing this turn", ["skip"]), ("Fortify here and defend", ["fortify"]))
    assert "idle" in check_choices([idle], {"d": "o1"}, PLAN, {"wars": ["Silla"]})["d"]
    assert check_choices([idle], {"d": "o2"}, PLAN, {"wars": ["Silla"]}) == {}
    assert check_choices([idle], {"d": "o1"}, PLAN, {}) == {}
