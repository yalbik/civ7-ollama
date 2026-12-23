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
    clean = _pick(raw, "turn", "age", "ageProgress", "mapSize", "legacyScores")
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
    clean["tree"] = _pick(raw.get("tree"), "tech", "civic")
    clean["rules"] = {
        "victories": [_pick(v, "type", "name", "rule") for v in rules.get("victories") or []],
        "legacyPaths": [_pick(v, "type", "name", "rule", "milestones") for v in rules.get("legacyPaths") or []],
    }
    return clean


def derived(snapshot: dict[str, Any]) -> dict[str, Any]:
    cities = snapshot.get("cities", [])
    units = snapshot.get("units", [])
    settlements = snapshot.get("settlements", {})
    founders = sum(1 for u in units if u.get("founder"))
    cap = settlements.get("cap")
    count = settlements.get("count", len(cities))
    hostiles = [u for u in snapshot.get("seen", {}).get("units", []) if u.get("hostile")]
    progress = snapshot.get("ageProgress") or [0, 0]
    scores = dict(snapshot.get("legacyScores") or [])
    legacy = {}
    for path in snapshot.get("rules", {}).get("legacyPaths", []):
        score = scores.get(path.get("type")) or 0
        ahead = [m for m in path.get("milestones", []) if m > score]
        legacy[path.get("type")] = {"score": score, "next_milestone": min(ahead) if ahead else None}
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
        "legacy_progress": legacy,
    }


def _near(a: Any, b: Any, radius: int) -> bool:
    # Coarse offset-grid distance; good enough to raise attention, not to move units.
    return bool(a and b) and max(abs(a[0] - b[0]), abs(a[1] - b[1])) <= radius
