from __future__ import annotations

from typing import Any

import pytest

from bridge.actions import validate_action

UNIT = {"owner": 1, "id": 5, "type": 26}


@pytest.mark.parametrize(("action", "why"), [
    ({"type": "run_script"}, "unknown action type"),
    ({"type": "declare_war", "other": 1, "args": {}}, "itself"),
    ({"type": "declare_war", "other": 0, "args": {"Player1": 0, "Player2": 1}}, "only act for player 1"),
    ({"type": "unit_command", "unit": UNIT, "command": "UNITCOMMAND_DELETE"}, "not allowed"),
    ({"type": "move_unit", "unit": {**UNIT, "owner": 0}, "x": 1, "y": 1}, "does not belong"),
    ({"type": "move_unit", "unit": UNIT, "x": 99, "y": 1}, "off the map"),
    ({"type": "move_unit", "unit": UNIT, "x": "1", "y": 1}, "must be int"),
    ({"type": "found_city", "unit": UNIT, "script": "x"}, "unexpected field"),
    ({"type": "unit_operation", "unit": UNIT, "operation": "UNITOPERATION_WMD_STRIKE"}, "not allowed"),
])
def test_unsafe_actions_are_refused(action: dict[str, Any], why: str) -> None:
    assert why in (validate_action(action, 1, (60, 38)) or "")


def test_recorded_menu_actions_are_accepted(decisions: list[dict[str, Any]]) -> None:
    for decision in decisions:
        for option in decision["options"]:
            assert validate_action(option["action"], 1, (60, 38)) is None
