"""Serve the lobby panel: publish installed models and apply the player's choice to config.json."""

from __future__ import annotations

import json
import logging
import os
import shutil
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bridge.cdp import GameLink
from bridge.config import ConfigError, parse_config
from bridge.ollama_client import OllamaClient, OllamaError

console = logging.getLogger("bridge")

MODEL_REFRESH_SECONDS = 10.0
_TAKE_REQUEST = ("(() => { const r = globalThis.__ollamaRequest ?? null; "
                 "globalThis.__ollamaRequest = null; return r; })()")


def save_choice(path: Path, model: str, think: Any, installed: list[str]) -> None:
    """Write the model and thinking level to the config, keeping the previous file as .bak."""
    if model not in installed:
        raise ConfigError(f"model '{model}' is not installed in Ollama")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    data["ollama"]["model"] = model
    data["ollama"]["think"] = think
    parse_config(data, path.parent)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    shutil.copy2(path, path.with_name(path.name + ".bak"))
    os.replace(temporary, path)


class MenuService:
    def __init__(self, config_path: Path, link: GameLink, client: Callable[[], OllamaClient],
                 seat: int) -> None:
        self.config_path = config_path
        self.link = link
        self.client = client
        self.seat = seat
        self._models: list[str] = []
        self._think_values: list[str] = []
        self._looked_up: tuple[str, float] | None = None
        self._error = ""
        self._choice_error = ""

    def _lookup(self, model: str) -> None:
        now = time.monotonic()
        if self._looked_up and self._looked_up[0] == model and now - self._looked_up[1] < MODEL_REFRESH_SECONDS:
            return
        self._looked_up = (model, now)
        try:
            client = self.client()
            self._models = client.installed_models()
            self._think_values = client.think_levels(model) if model in self._models else []
            self._error = "" if model in self._models else f"model '{model}' is not installed"
        except OllamaError as exc:
            self._models, self._think_values, self._error = [], [], str(exc)

    def tick(self) -> None:
        request = self.link.call(_TAKE_REQUEST, idempotent=False)
        settings = json.loads(self.config_path.read_text(encoding="utf-8-sig"))["ollama"]
        if isinstance(request, dict):
            try:
                save_choice(self.config_path, request.get("model", ""), request.get("think"), self._models)
                self._choice_error = ""
                console.info("Saved the choice made in the game: %s, thinking %s",
                             request.get("model"), request.get("think"))
            except (ConfigError, ValueError, OSError) as exc:
                self._choice_error = str(exc)
                console.warning("Could not save the choice made in the game: %s", exc)
            settings = json.loads(self.config_path.read_text(encoding="utf-8-sig"))["ollama"]
        self._lookup(settings["model"])
        published = {
            "seat": self.seat,
            "model": settings["model"],
            "think": settings["think"],
            "models": self._models,
            "thinkValues": self._think_values,
            "configPath": str(self.config_path),
            "error": self._choice_error or self._error,
        }
        self.link.call(f"(globalThis.__ollamaHost = Object.assign({json.dumps(published)}, "
                       "{at: Date.now()}), true)")
