"""The in-game half of the safety rules, run in Node against a mock game."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SCENARIO = Path(__file__).resolve().parents[1] / "agent_scenario.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_agent_refuses_unsafe_operations_and_hides_unseen_units() -> None:
    result = subprocess.run(["node", str(SCENARIO)], capture_output=True, text=True, check=True, timeout=60)
    out = json.loads(result.stdout)
    assert out["ok"] is True
    assert out["war"] == "that would declare war"
    assert "not owned" in out["unowned"]
    assert out["illegal"] is False
    assert "not the local player" in out["notOurTurn"]
    assert out["sent"] == 1  # only the legal move reached sendRequest
    assert out["visibleForeignUnits"] == [[4, 3]]
    assert out["foreignCities"] == 0
