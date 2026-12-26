"""Fog-of-war whitelist for agent snapshots, plus facts the model should not have to derive.

The agent already filters by visibility inside the game. This second pass copies
only known fields, so a new or hidden field can never reach a prompt by accident.
"""

from __future__ import annotations

from typing import Any

THREAT_RADIUS = 3


def _pick(source: Any, *keys: str) -> dict[str, Any]:
    if not isinstance(source, dict):
        return {}
    return {k: source[k] for k in keys if k in source}


def _visible(items: Any, *keys: str) -> list[dict[str, Any]]:
    return [
        _pick(item, *keys) for item in items or []
        if isinstance(item, dict) and item.get("visible", True) is not False and not item.get("unexplored")
    ]


def sanitize(raw: dict[str, Any]) -> dict[str, Any]:
    seen = raw.get("seen") or {}
    rules = raw.get("rules") or {}
    clean = _pick(raw, "turn", "age", "ageProgress", "mapSize", "victoryStandings")
    clean["me"] = _pick(raw.get("me"), "leaderType", "leader", "civType", "civ", "leaderTraits", "civTraits")
    clean["economy"] = _pick(raw.get("economy"), "gold", "influence", "goldPerTurn", "science", "culture",
                             "production", "food", "happiness")
    clean["settlements"] = _pick(raw.get("settlements"), "count", "cap")
    clean["cities"] = _visible(raw.get("cities"), "name", "town", "capital", "at", "population", "queue", "unrest")
    clean["units"] = _visible(raw.get("units"), "type", "at", "moves", "hp", "maxHp", "civilian", "founder")
    clean["research"] = _pick(raw.get("research"), "tech", "civic")
    clean["known"] = _visible(raw.get("known"), "id", "name", "civ", "kind", "atWar")
    clean["seen"] = {
        "units": _visible(seen.get("units"), "owner", "type", "at", "distance", "hostile"),
        # A settlement revealed earlier is legitimately remembered even when not currently visible.
        "cities": [_pick(c, "owner", "at", "distance", "visible") for c in seen.get("cities") or []
                   if isinstance(c, dict) and not c.get("unexplored")],
    }
    clean["resources"] = _visible(raw.get("resources"), "at", "resource")
    # Events the agent inferred from the notification queue and the unit/city
    # diff between turns. Whitelist the shape so a malformed event (and any
    # text the game put inside one) cannot reach the prompt.
    clean["events"] = [
        {"kind": e["kind"], "text": str(e["text"])[:200]}
        for e in raw.get("events") or []
        if isinstance(e, dict) and e.get("kind") in ("unit_lost", "city_lost", "city_gained",
                                                     "war_declared", "war_ended", "player_met", "settlement_lost")
        and isinstance(e.get("text"), str)
    ]
    clean["tree"] = _pick(raw.get("tree"), "tech", "civic")
    clean["rules"] = {
        "victories": [_pick(v, "type", "name", "rule") for v in rules.get("victories") or []],
    }
    return clean


def _clean_events(raw_events: Any) -> list[dict[str, Any]]:
    """Keep only well-formed event entries; the text is bridge-authored, not raw game text."""
    events: list[dict[str, Any]] = []
    for e in raw_events or []:
        if not isinstance(e, dict):
            continue
        kind, text = e.get("kind"), e.get("text")
        if isinstance(kind, str) and kind and isinstance(text, str) and text.strip():
            events.append({"kind": kind, "text": text.strip()[:200]})
    return events


def derived(snapshot: dict[str, Any]) -> dict[str, Any]:
    cities = snapshot.get("cities", [])
    units = snapshot.get("units", [])
    settlements = snapshot.get("settlements", {})
    founders = sum(1 for u in units if u.get("founder"))
    cap = settlements.get("cap")
    count = settlements.get("count", len(cities))
    hostiles = [u for u in snapshot.get("seen", {}).get("units", []) if u.get("hostile")]
    progress = snapshot.get("ageProgress") or [0, 0]
    return {
        "settlement_room": None if cap is None else cap - count - founders,
        "founders": founders,
        "military_units": sum(1 for u in units if not u.get("civilian") and not u.get("founder")),
        "threatened_cities": sorted({
            c["name"] for c in cities for h in hostiles
            if _near(c.get("at"), h.get("at"), THREAT_RADIUS)
        }),
        "hostiles_in_sight": len(hostiles),
        "age_progress_percent": round(100 * progress[0] / progress[1]) if progress[1] else 0,
        "wars": [k["name"] for k in snapshot.get("known", []) if k.get("atWar") and k.get("kind") == "major"],
        "dominance_window": dominance_window(snapshot.get("age"), round(100 * progress[0] / progress[1]) if progress[1] else 0),
        "victory_standings": victory_standings(snapshot),
        "events": _clean_events(snapshot.get("events")),
    }


def dominance_window(age: Any, progress_percent: int) -> str:
    """The current dominance threshold window (1.5.1): the multiple of the
    second-place score a dominance victory needs, or 'not yet reachable'."""
    if age == "AGE_ANTIQUITY" or (age == "AGE_EXPLORATION" and progress_percent < 50):
        return "not yet reachable (Transcendent needs 6x second place from 50% of Exploration)"
    if age == "AGE_EXPLORATION" and progress_percent < 80:
        return "Transcendent: 6x the second-place score, held 5 turns"
    if age == "AGE_EXPLORATION" or (age == "AGE_MODERN" and progress_percent < 20):
        return "Crushing: 4x the second-place score, held 5 turns"
    if age == "AGE_MODERN" and progress_percent < 40:
        return "Decisive: 3x the second-place score, held 5 turns"
    if age == "AGE_MODERN" and progress_percent < 60:
        return "Momentous: 2x the second-place score, held 5 turns"
    if age == "AGE_MODERN" and progress_percent < 80:
        return "Substantive: 1.5x the second-place score, held 5 turns"
    if age == "AGE_MODERN":
        return "Narrow: 1.25x the second-place score, held 5 turns"
    return "unknown"


def victory_standings(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Only the standings the game reported for this player (fog-of-war safe).

    Raw standings are accepted only as a list of {type, rank, score} dicts
    with integer rank/score; anything else is dropped so a malformed or
    leaked field can never reach a prompt."""
    standings: dict[str, Any] = {}
    for entry in snapshot.get("victoryStandings") or []:
        if not isinstance(entry, dict):
            continue
        kind, rank, score = entry.get("type"), entry.get("rank"), entry.get("score")
        if isinstance(kind, str) and isinstance(rank, int) and isinstance(score, int) \
                and not isinstance(rank, bool) and not isinstance(score, bool):
            standings[kind] = {"rank": rank, "score": score}
    return standings


def _near(a: Any, b: Any, radius: int) -> bool:
    # Coarse offset-grid distance; good enough to raise attention, not to move units.
    return bool(a and b) and max(abs(a[0] - b[0]), abs(a[1] - b[1])) <= radius
