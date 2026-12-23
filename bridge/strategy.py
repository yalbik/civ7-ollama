"""Persistent per-opponent strategy: the plan survives turns, reloads and restarts."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

PATHS = ("science", "culture", "economic", "military")
CONDITIONS = (*PATHS, "score")
WAR_STANCES = ("defensive", "opportunistic", "aggressive")


@dataclass
class Strategy:
    primary: str
    fallback: str
    legacy_path: str
    war_stance: str
    opening_plan: list[str] = field(default_factory=list)
    tech_priorities: list[str] = field(default_factory=list)
    civic_priorities: list[str] = field(default_factory=list)
    scores: dict[str, int] = field(default_factory=dict)
    rationale: str = ""
    engine_evidence: str = ""
    legacy_justification: str = ""
    age: str = ""
    civ: str = ""
    reviewed_turn: int = 0
    city_count: int = 0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Strategy:
        known = {f.name for f in fields(cls)}
        strategy = cls(**{k: v for k, v in data.items() if k in known})
        if strategy.primary not in CONDITIONS or strategy.fallback not in CONDITIONS:
            raise ValueError("strategy names an unknown victory condition")
        if strategy.legacy_path not in PATHS or strategy.war_stance not in WAR_STANCES:
            raise ValueError("strategy has an unknown legacy path or war stance")
        return strategy

    def summary(self) -> str:
        return (f"primary {self.primary}, fallback {self.fallback}, legacy path {self.legacy_path}, "
                f"war stance {self.war_stance}")


def review_trigger(strategy: Strategy, snapshot: dict[str, Any]) -> str | None:
    """A reason that allows the primary victory to change (spec §4.2), if any."""
    if strategy.age != snapshot.get("age"):
        return "a new age began"
    if strategy.civ != snapshot.get("me", {}).get("civType"):
        return "the civilization changed"
    if len(snapshot.get("cities", [])) < strategy.city_count:
        return "a settlement was lost"
    return None


def review_due(strategy: Strategy, snapshot: dict[str, Any], every: int) -> bool:
    return review_trigger(strategy, snapshot) is not None or snapshot.get("turn", 0) - strategy.reviewed_turn >= every


def state_path(directory: Path, game_id: str, seat: int) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in game_id)
    return directory / f"{safe}-seat{seat}.json"


def save_strategy(path: Path, strategy: Strategy) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(asdict(strategy), indent=1), encoding="utf-8")
    os.replace(temporary, path)


def load_strategy(path: Path, snapshot: dict[str, Any]) -> Strategy | None:
    """Restore a saved plan if it still fits the game, else None so it is re-derived."""
    try:
        strategy = Strategy.from_dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return None
    # Turn numbers restart each age, so only compare them within one age.
    if strategy.age == snapshot.get("age") and strategy.reviewed_turn > snapshot.get("turn", 0):
        return None
    if strategy.civ != snapshot.get("me", {}).get("civType") and strategy.age == snapshot.get("age"):
        return None
    return strategy
