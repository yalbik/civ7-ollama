"""Persistent per-opponent strategy: the plan survives turns, reloads and restarts."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

PATHS = ("science", "culture", "economic", "military")
CONDITIONS = (*PATHS, "score")
# Triumph focus families: the attribute family whose Major Triumphs the plan pushes
# this Age (1.5.1 replaced Legacy Paths with Triumphs). Focuses are the victory
# families, not Diplomatic/Expansionist: those feed Triumphs through Dedications
# and Attribute Points, but the focus names the victory engine being banked.
WAR_STANCES = ("defensive", "opportunistic", "aggressive")


@dataclass
class Task:
    """One checkable step in the rolling task chain, handed from turn to turn."""

    id: str
    text: str
    due_turn: int | None = None
    blocked: bool = False

    def describe(self) -> str:
        suffix = []
        if self.due_turn is not None:
            suffix.append(f"due turn {self.due_turn}")
        if self.blocked:
            suffix.append("blocked")
        return f"[{self.id}] {self.text}" + (f" ({', '.join(suffix)})" if suffix else "")


def _coerce_tasks(raw: Any) -> list[Task]:
    """Keep well-formed tasks from saved JSON or a model proposal; drop the rest."""
    tasks: list[Task] = []
    if not isinstance(raw, list):
        return tasks
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        text = entry.get("text")
        if not isinstance(text, str) or len(text.strip()) < 8:
            continue
        due = entry.get("due_turn")
        if due is not None and not isinstance(due, int):
            due = None
        tasks.append(Task(id=str(entry.get("id") or f"t{len(tasks) + 1}"),
                          text=text.strip(), due_turn=due, blocked=bool(entry.get("blocked"))))
        if len(tasks) >= 10:
            break
    return tasks


def _coerce_targets(raw: Any) -> list[dict[str, str]]:
    """Keep well-formed settlement targets (tile + reason); drop the rest."""
    targets: list[dict[str, str]] = []
    if not isinstance(raw, list):
        return targets
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        tile, reason = entry.get("tile"), entry.get("reason")
        if isinstance(tile, str) and isinstance(reason, str) and tile.strip() and len(reason.strip()) >= 8:
            targets.append({"tile": tile.strip(), "reason": reason.strip()})
        if len(targets) >= 4:
            break
    return targets


@dataclass
class Strategy:
    primary: str
    fallback: str
    triumph_focus: str
    war_stance: str
    opening_plan: list[str] = field(default_factory=list)
    tech_priorities: list[str] = field(default_factory=list)
    civic_priorities: list[str] = field(default_factory=list)
    next_tasks: list[Task] = field(default_factory=list)
    campaign_plan: str = ""
    settlement_targets: list[dict[str, str]] = field(default_factory=list)
    done_research: list[str] = field(default_factory=list)
    scores: dict[str, int] = field(default_factory=dict)
    rationale: str = ""
    engine_evidence: str = ""
    focus_justification: str = ""
    age: str = ""
    civ: str = ""
    reviewed_turn: int = 0
    city_count: int = 0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Strategy:
        if not isinstance(data, dict):
            raise ValueError("strategy data is not an object")
        # Saved plans from the pre-1.4.0 build stored legacy_path /
        # legacy_justification; the 1.5.1 model uses triumph_focus.
        if "triumph_focus" not in data and "legacy_path" in data:
            data = {**data, "triumph_focus": data["legacy_path"]}
        if "focus_justification" not in data and "legacy_justification" in data:
            data = {**data, "focus_justification": data["legacy_justification"]}
        known = {f.name for f in fields(cls)}
        kwargs = {k: v for k, v in data.items() if k in known}
        if isinstance(kwargs.get("next_tasks"), list) and kwargs["next_tasks"] \
                and not all(isinstance(t, Task) for t in kwargs["next_tasks"]):
            kwargs["next_tasks"] = _coerce_tasks(kwargs["next_tasks"])
        kwargs["settlement_targets"] = _coerce_targets(kwargs.get("settlement_targets"))
        kwargs["done_research"] = [str(item) for item in kwargs.get("done_research") or []
                                   if isinstance(item, str) and item.strip()][:24]
        strategy = cls(**kwargs)
        if strategy.primary not in CONDITIONS or strategy.fallback not in CONDITIONS:
            raise ValueError("strategy names an unknown victory condition")
        if strategy.triumph_focus not in PATHS or strategy.war_stance not in WAR_STANCES:
            raise ValueError("strategy has an unknown Triumph focus or war stance")
        return strategy

    def summary(self) -> str:
        return (f"primary {self.primary}, fallback {self.fallback}, Triumph focus {self.triumph_focus}, "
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


def review_due(strategy: Strategy, snapshot: dict[str, Any], every: int, divergences: list[str] | None = None) -> bool:
    return (review_trigger(strategy, snapshot) is not None
            or snapshot.get("turn", 0) - strategy.reviewed_turn >= every
            or divergence_repeated(divergences or []) is not None)


def state_path(directory: Path, game_id: str, seat: int) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in game_id)
    return directory / f"{safe}-seat{seat}.json"


def save_strategy(path: Path, strategy: Strategy) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(asdict(strategy), indent=1), encoding="utf-8")
    os.replace(temporary, path)


HISTORY_KEEP = 24


def save_history(path: Path, history: list[str]) -> None:
    """Persist bridge-authored turn summaries so a restart keeps the Recent turns view."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"history": history[-HISTORY_KEEP:]}, indent=1), encoding="utf-8")
    os.replace(temporary, path)


def load_history(path: Path) -> list[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [item for item in data.get("history", []) if isinstance(item, str)][:HISTORY_KEEP] \
        if isinstance(data, dict) else []


def divergence_repeated(divergences: list[str], repeats: int = 3) -> str | None:
    """The divergence wording repeated for `repeats` straight turns, or None."""
    if len(divergences) < repeats:
        return None
    last = divergences[-1]
    if last and all(d == last for d in divergences[-repeats:]):
        return last
    return None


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
