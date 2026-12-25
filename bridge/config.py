"""Load and validate ``config.json``. Every error names the offending key."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

THINK_VALUES: tuple[Any, ...] = (True, False, "low", "medium", "high", "xhigh")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class OllamaConfig:
    base_url: str
    model: str
    num_ctx: int
    think: bool | str
    keep_alive: str
    timeout_seconds: float
    temperature: float
    temperature_strategist: float


@dataclass(frozen=True)
class BridgeConfig:
    debugger_host: str
    debugger_port: int
    poll_seconds: float


@dataclass(frozen=True)
class GameConfig:
    seat: int
    max_model_calls_per_turn: int
    max_actions_per_turn: int
    max_turn_seconds: float
    strategy_review_turns: int


@dataclass(frozen=True)
class LoggingConfig:
    dir: Path
    state_dir: Path
    log_thinking: bool
    log_raw_json: bool


@dataclass(frozen=True)
class Config:
    ollama: OllamaConfig
    bridge: BridgeConfig
    game: GameConfig
    logging: LoggingConfig


def _section(data: dict[str, Any], name: str, keys: dict[str, tuple[type, ...]]) -> dict[str, Any]:
    section = data.get(name)
    if not isinstance(section, dict):
        raise ConfigError(f"config: '{name}' must be an object")
    for key in section.keys() - keys.keys():
        raise ConfigError(f"config: unknown key '{name}.{key}'")
    for key, types in keys.items():
        if key not in section:
            raise ConfigError(f"config: missing key '{name}.{key}'")
        value = section[key]
        if not isinstance(value, types) or (isinstance(value, bool) and bool not in types):
            expected = " or ".join(t.__name__ for t in types)
            raise ConfigError(f"config: '{name}.{key}' must be {expected}, got {value!r}")
    return section


def _positive(section: str, values: dict[str, Any], *keys: str) -> None:
    for key in keys:
        if values[key] <= 0:
            raise ConfigError(f"config: '{section}.{key}' must be greater than 0")


def parse_config(data: Any, base_dir: Path) -> Config:
    if not isinstance(data, dict):
        raise ConfigError("config: the file must contain a JSON object")
    for key in data.keys() - {"ollama", "bridge", "game", "logging"}:
        raise ConfigError(f"config: unknown key '{key}'")
    number = (int, float)
    ollama = _section(data, "ollama", {
        "base_url": (str,), "model": (str,), "num_ctx": (int,), "think": (bool, str), "keep_alive": (str,),
        "timeout_seconds": number, "temperature": number, "temperature_strategist": number,
    })
    bridge = _section(data, "bridge", {"debugger_host": (str,), "debugger_port": (int,), "poll_seconds": number})
    game = _section(data, "game", {
        "seat": (int,), "max_model_calls_per_turn": (int,), "max_actions_per_turn": (int,),
        "max_turn_seconds": number, "strategy_review_turns": (int,),
    })
    logging = _section(data, "logging", {"dir": (str,), "state_dir": (str,), "log_thinking": (bool,), "debug": (dict,)})
    debug = _section(logging, "debug", {"log_raw_json": (bool,)})

    # ollama.timeout_seconds may be 0, which means the model call has no cap;
    # game.max_turn_seconds still gates whether a new call may start.
    _positive("ollama", ollama, "num_ctx")
    if ollama["timeout_seconds"] < 0:
        raise ConfigError("config: 'ollama.timeout_seconds' must be 0 (unlimited) or greater than 0")
    _positive("bridge", bridge, "debugger_port", "poll_seconds")
    _positive("game", game, "max_model_calls_per_turn", "max_actions_per_turn", "max_turn_seconds",
              "strategy_review_turns")
    if ollama["think"] not in THINK_VALUES:
        raise ConfigError(f"config: 'ollama.think' must be one of {THINK_VALUES}")
    if not ollama["base_url"].startswith(("http://127.0.0.1", "http://localhost")):
        raise ConfigError("config: 'ollama.base_url' must point at this computer (127.0.0.1)")
    if bridge["debugger_host"] not in ("127.0.0.1", "localhost"):
        raise ConfigError("config: 'bridge.debugger_host' must be 127.0.0.1")
    if game["seat"] < 0:
        raise ConfigError("config: 'game.seat' must be 0 or greater")
    return Config(
        ollama=OllamaConfig(**ollama),
        bridge=BridgeConfig(**bridge),
        game=GameConfig(**game),
        logging=LoggingConfig(
            dir=base_dir / logging["dir"],
            state_dir=base_dir / logging["state_dir"],
            log_thinking=logging["log_thinking"],
            log_raw_json=debug["log_raw_json"],
        ),
    )


def load_config(path: Path) -> Config:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    except ValueError as exc:
        raise ConfigError(f"{path} is not valid JSON: {exc}") from exc
    return parse_config(data, path.resolve().parent)
