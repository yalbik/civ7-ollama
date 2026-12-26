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
    assert out["unstickIsList"] is True
    assert out["unstickNotes"] == ["held a unit in place"]
    assert out["blockingAfterUnstick"] == "NONE"
    assert out["endTurnCleared"] is True
    assert out["endTurnBlockedAfterClear"] == "NONE"
    assert out["turnCompletes"] == 1
    assert out["endTurnRefused"] is False
    assert out["endTurnBlocked"] == "UNITS"
    assert out["turnCompletesSticky"] == 1
    # Events: the first snapshot only seeds the roster; the next turn's
    # missing settler is reported once, and notifications report their kind.
    assert out["seedEvents"] == []
    assert any(e["kind"] == "unit_lost" and "(20,10)" in e["text"] for e in out["lostEvents"])
    assert out["lostEventsAgain"] == []
    assert any(e["kind"] == "city_lost" for e in out["notificationEvents"])
