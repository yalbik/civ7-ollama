"""Typed access to the injected game agent (``agent.js``)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from bridge.cdp import GameLink

SOURCE = Path(__file__).with_name("agent.js")


class GameAgent:
    """Calls into ``globalThis.__ollama``, re-injecting it after a UI reload."""

    def __init__(self, link: GameLink | None = None) -> None:
        self.link = link or GameLink()
        self._source = SOURCE.read_text(encoding="utf-8")
        self.version = hashlib.sha256(self._source.encode()).hexdigest()[:12]

    def _ensure(self) -> None:
        if self.link.call("globalThis.__ollama ? globalThis.__ollama.version ?? null : null") != self.version:
            self.link.call(self._source)
            self.link.call(f"(globalThis.__ollama.version = '{self.version}')")

    def _invoke(self, name: str, *args: Any, mutates: bool = False) -> Any:
        self._ensure()
        arguments = ", ".join(json.dumps(a) for a in args)
        return self.link.call(f"globalThis.__ollama.{name}({arguments})", idempotent=not mutates)

    def status(self) -> dict[str, Any]:
        return self._invoke("status")

    def snapshot(self, seat: int) -> dict[str, Any]:
        return self._invoke("snapshot", seat)

    def decisions(self, seat: int) -> list[dict[str, Any]]:
        return self._invoke("decisions", seat)

    def take_seat(self, seat: int, message: str) -> dict[str, Any]:
        return self._invoke("takeSeat", seat, message, mutates=True)

    def set_cover(self, message: str) -> None:
        self._invoke("setCover", message)

    def release_seat(self) -> None:
        self._invoke("releaseSeat")

    def leave_defeat(self, seat: int) -> bool:
        return self._invoke("leaveDefeat", seat, mutates=True)

    def execute(self, seat: int, action: dict[str, Any]) -> dict[str, Any]:
        return self._invoke("execute", seat, action, mutates=True)

    def verify(self, seat: int, action: dict[str, Any], before: str | None) -> bool | None:
        return self._invoke("verify", seat, action, before)

    def unstick(self, seat: int) -> list[str]:
        return self._invoke("unstick", seat, mutates=True)

    def force_clear_units(self, seat: int) -> list[str]:
        return self._invoke("forceClearUnits", seat, mutates=True)

    def end_turn(self, seat: int) -> dict[str, Any]:
        return self._invoke("endTurn", seat, mutates=True)
