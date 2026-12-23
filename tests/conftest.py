from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from bridge.config import Config, parse_config

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


def fixture(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def config_data() -> dict[str, Any]:
    return copy.deepcopy(json.loads((ROOT / "config.json").read_text(encoding="utf-8")))


@pytest.fixture
def config(config_data: dict[str, Any], tmp_path: Path) -> Config:
    return parse_config(config_data, tmp_path)


@pytest.fixture
def snapshot() -> dict[str, Any]:
    """A real turn-8 snapshot recorded from the game."""
    return fixture("snapshot")


@pytest.fixture
def decisions() -> list[dict[str, Any]]:
    return fixture("decisions")
