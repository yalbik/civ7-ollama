from __future__ import annotations

from typing import Any

import pytest

from bridge.cdp import GameConnectionError, GameJsError, GameLink
from tests.fakes.fake_debugger import FakeDebugger


def test_dropped_link_resends_reads_but_never_mutations() -> None:
    with FakeDebugger(lambda _js: None) as fake:
        link = GameLink(port=fake.port)
        with pytest.raises(GameConnectionError):
            link.call("Game.turn")
        assert fake.commands == ["Game.turn"] * 3

        fake.commands.clear()
        with pytest.raises(GameConnectionError):
            link.call("sendRequest()", idempotent=False)
        assert fake.commands == ["sendRequest()"]


def test_values_round_trip_and_javascript_errors_raise() -> None:
    replies: dict[str, dict[str, Any]] = {"big": {"ok": {"text": "é" * 70000}}, "boom": {"error": "ReferenceError: nope"}}
    with FakeDebugger(lambda js: replies[js]) as fake:
        link = GameLink(port=fake.port)
        assert link.call("big") == {"text": "é" * 70000}
        with pytest.raises(GameJsError, match="nope"):
            link.call("boom")
