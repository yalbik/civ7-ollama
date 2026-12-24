"""Declared action objects the bridge may execute, and their pure validation.

The model never writes these. It picks an option key, and the option carries an
action built by the game agent from a canStart()-verified menu. This check runs
again before anything is sent to the game.
"""

from __future__ import annotations

from typing import Any

# type -> fields that must be present besides "type"
ACTION_FIELDS: dict[str, dict[str, type]] = {
    "no_action": {},
    "found_city": {"unit": dict},
    "move_unit": {"unit": dict, "x": int, "y": int},
    "attack": {"unit": dict, "x": int, "y": int},
    "unit_operation": {"unit": dict, "operation": str},
    "unit_command": {"unit": dict, "command": str},
    "trade_route": {"unit": dict, "x": int, "y": int},
    "promote_unit": {"unit": dict, "name": str, "args": dict},
    "set_production": {"city": dict, "item": str, "args": dict},
    "expand_city": {"city": dict, "x": int, "y": int},
    "add_specialist": {"city": dict, "args": dict},
    "set_town_focus": {"city": dict, "name": str, "args": dict},
    "purchase": {"city": dict, "item": str, "args": dict},
    "upgrade_town": {"city": dict, "args": dict},
    "raze_city": {"city": dict, "name": str, "args": dict},
    "city_attack": {"city": dict, "x": int, "y": int},
    "select_capital": {"city": dict, "args": dict},
    "set_tech": {"node": str, "args": dict},
    "set_civic": {"node": str, "args": dict},
    "set_government": {"name": str, "args": dict},
    "set_policy": {"name": str, "args": dict},
    "choose_celebration": {"name": str, "args": dict},
    "choose_pantheon": {"name": str, "args": dict},
    "found_religion": {"name": str, "args": dict},
    "add_belief": {"name": str, "args": dict},
    "choose_narrative": {"name": str, "args": dict},
    "buy_attribute": {"name": str, "args": dict},
    "choose_city_state_bonus": {"name": str, "args": dict},
    "choose_syncretism": {"name": str, "op": int, "args": dict},
    "choose_age_civ": {"civ": str, "name": str},
    "add_dedication": {"name": str, "args": dict},
    "finish_dedications": {},
    "assign_resources": {},
    "first_meet": {"other": int, "attitude": str, "args": dict},
    "declare_war": {"other": int, "args": dict},
    "propose_peace": {"other": int},
    "diplomatic_action": {"other": int, "name": str, "op": int, "args": dict},
    "respond_diplomacy": {"id": int, "args": dict},
    "answer_call_to_arms": {"join": bool, "ally": int, "enemy": int},
    "answer_deal": {"other": int, "accept": bool},
}

UNIT_OPERATIONS = frozenset({
    "UNITOPERATION_AUTOMATE_EXPLORE", "UNITOPERATION_REST_UNTIL_HEALED", "UNITOPERATION_FORTIFY",
    "UNITOPERATION_ALERT", "UNITOPERATION_SKIP_TURN", "UNITOPERATION_EXCAVATE", "UNITOPERATION_RESEARCH_ARTIFACTS",
    "UNITOPERATION_PILLAGE", "UNITOPERATION_SPREAD_RELIGION",
})
UNIT_COMMANDS = frozenset({
    "UNITCOMMAND_UPGRADE", "UNITCOMMAND_UPGRADE_ARMY", "UNITCOMMAND_PACK_ARMY", "UNITCOMMAND_UNPACK_ARMY",
    "UNITCOMMAND_ACTIVATE_GREAT_PERSON", "UNITCOMMAND_RESETTLE",
})


def validate_action(action: Any, seat: int, map_size: tuple[int, int] | None = None) -> str | None:
    """Return why ``action`` must not be executed, or None."""
    if not isinstance(action, dict):
        return "action is not an object"
    kind = action.get("type")
    if not isinstance(kind, str) or kind not in ACTION_FIELDS:
        return f"unknown action type {kind!r}"
    fields = ACTION_FIELDS[kind]
    for name, expected in fields.items():
        value = action.get(name)
        if not isinstance(value, expected) or (expected is not bool and isinstance(value, bool)):
            return f"{kind}: '{name}' must be {expected.__name__}"
    for extra in action.keys() - fields.keys() - {"type"}:
        return f"{kind}: unexpected field '{extra}'"
    for name in ("unit", "city"):
        if name in fields and action[name].get("owner") != seat:
            return f"{kind}: the {name} does not belong to player {seat}"
    if "x" in fields and map_size:
        width, height = map_size
        if not (0 <= action["x"] < width and 0 <= action["y"] < height):
            return f"{kind}: ({action['x']},{action['y']}) is off the map"
    for name in ("other", "enemy", "ally"):
        if name in fields and action[name] == seat:
            return f"{kind}: '{name}' cannot be player {seat} itself"
    if "args" in fields:
        for key in ("Player1",):
            if action["args"].get(key, seat) != seat:
                return f"{kind}: may only act for player {seat}"
    if kind == "unit_operation" and action["operation"] not in UNIT_OPERATIONS:
        return f"unit_operation: '{action['operation']}' is not allowed"
    if kind == "unit_command" and action["command"] not in UNIT_COMMANDS:
        return f"unit_command: '{action['command']}' is not allowed"
    return None
