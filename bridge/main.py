"""Run the bridge: ``python -m bridge.main --config config.json``."""

from __future__ import annotations

import argparse
import logging
import time
import traceback
from pathlib import Path

from bridge import prompts
from bridge.agent import GameAgent
from bridge.cdp import GameConnectionError, GameLink, GameLinkError
from bridge.config import Config, ConfigError, load_config
from bridge.engine import SeatController, SeatLost
from bridge.logger import GameLog
from bridge.menu import MenuService
from bridge.ollama_client import ModelClient, OllamaClient, OllamaError
from bridge.strategy import state_path
from bridge.stub import StubModel

console = logging.getLogger("bridge")


def build_model(config: Config, stub: bool) -> tuple[ModelClient, str, bool | str, list[str]]:
    """Create and validate the model for a game. Raises rather than substituting another one."""
    if stub:
        return StubModel(), "rule-based stub", False, []
    warnings: list[str] = []

    def warn(message: str) -> None:
        warnings.append(message)
        console.warning(message)

    client = OllamaClient(config.ollama)
    client.validate(warn)
    return client, config.ollama.model, client.think, warnings


class Bridge:
    def __init__(self, config: Config, game: GameAgent, *, stub: bool = False,
                 config_path: Path | None = None) -> None:
        self.config = config
        self.game = game
        self.stub = stub
        self.config_path = config_path
        self.model, self.model_name, self.think, self.warnings = build_model(config, stub)
        self.menu = None
        if config_path is not None:
            self.menu = MenuService(config_path, game.link, lambda: OllamaClient(self.config.ollama),
                                    config.game.seat)
        self.controller: SeatController | None = None
        self.game_id: str | None = None
        self.last_turn = 0
        self.age: str | None = None
        self.victory: str | None = None
        self.turns_played = 0
        self.defeated = False
        self._notice = ""

    def _say(self, message: str) -> None:
        if message != self._notice:
            console.info(message)
            self._notice = message

    def _refresh_settings(self) -> None:
        """Model settings are read when a game starts and then stay fixed for that game."""
        if self.config_path is None:
            return
        config = load_config(self.config_path)
        if config.ollama != self.config.ollama:
            self.model, self.model_name, self.think, self.warnings = build_model(config, self.stub)
        self.config = config

    def _new_controller(self, game_id: str) -> SeatController:
        self._refresh_settings()
        config = self.config
        log = GameLog(config.logging.dir, config.game.seat, log_thinking=config.logging.log_thinking,
                      log_raw_json=config.logging.log_raw_json)
        log.header(model=self.model_name, num_ctx=config.ollama.num_ctx, think=self.think,
                   prompt_version=f"{prompts.PROMPT_VERSION} ({prompts.prompt_hash()})", game=game_id)
        for warning in self.warnings:
            log.warning(warning)
        console.info("Logging this game to %s", log.path)
        return SeatController(self.game, self.model, config, log,
                              state_path(config.logging.state_dir, game_id, config.game.seat))

    def step(self) -> None:
        """Look at the game once and play the seat's turn if it is waiting."""
        seat = self.config.game.seat
        status = self.game.status()
        if status.get("inShell") and self.menu:
            self.menu.tick()
        if not status.get("inGame") or status.get("load") != 8:
            self._say("Waiting for a game to be running.")
            return
        if not status.get("isHotseat") or seat not in status.get("humans", []):
            self._say(f"This game is not a hotseat game with {self.model_name} as a human seat; not playing.")
            return
        game_id = status["gameId"]
        new_age = status.get("age") != self.age
        if game_id != self.game_id or (status["turn"] < self.last_turn and not new_age):
            self.controller = self._new_controller(game_id)
            self.game_id = game_id
            self.defeated = False
        elif new_age and self.controller:
            self.controller.log.line(f"A new age began: {status.get('age')}")
        self.age = status.get("age")
        self.last_turn = status["turn"]
        if status.get("victory") and status["victory"] != self.victory and self.controller:
            self.victory = status["victory"]
            console.info(self.victory)
            self.controller.log.line(f"Game over on turn {status['turn']}: {self.victory}.")
        if status.get("local") == seat and status.get("alive") is False:
            assert self.controller is not None
            if self.game.leave_defeat(seat):
                self._say(f"{self.model_name} has been defeated.")
                if not self.defeated:
                    self.defeated = True
                    self.controller.log.line(f"Defeated on turn {status['turn']}. The Ollama opponent is out of the game.")
            return
        if status.get("local") != seat or not status.get("active") or status.get("sent"):
            self._say(f"Turn {status['turn']}: waiting for {self.model_name}'s turn.")
            return
        assert self.controller is not None
        self._say(f"Turn {status['turn']}: playing.")
        if self.controller.play_turn():
            self.turns_played += 1
        else:
            # A turn that could not be completed must not be re-entered every
            # poll: the bridge backs off, and the log explains why.
            console.warning("Turn %s was not completed; waiting before trying again.", status["turn"])
            time.sleep(max(30.0, self.config.bridge.poll_seconds * 60))

    def run(self, max_turns: int | None = None) -> None:
        while max_turns is None or self.turns_played < max_turns:
            try:
                self.step()
            except SeatLost as exc:
                self._say(str(exc))
            except GameConnectionError:
                self._say("Waiting for Civilization VII (is the game running?).")
            except GameLinkError as exc:
                # Includes screens changing under us; the next poll re-reads the game.
                console.warning("Game call failed: %s", exc)
                if self.controller:
                    self.controller.log.warning(f"game call failed: {str(exc)[:200]}")
                time.sleep(2)
            except (ConfigError, OllamaError) as exc:
                self._say(f"Not playing until this is fixed: {exc}")
                time.sleep(5)
            except Exception:
                # One bad poll must not end a long session: log the traceback
                # and try again on the next poll.
                traceback.print_exc()
                if self.controller:
                    self.controller.log.warning("unexpected error: " + traceback.format_exc(limit=3)[-300:])
                time.sleep(5)
            time.sleep(self.config.bridge.poll_seconds)


def build(config: Config, stub: bool, config_path: Path | None = None) -> Bridge:
    link = GameLink(config.bridge.debugger_host, config.bridge.debugger_port)
    return Bridge(config, GameAgent(link), stub=stub, config_path=config_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Play a Civilization VII hotseat seat with an Ollama model.")
    parser.add_argument("--config", type=Path, default=Path("config.json"))
    parser.add_argument("--stub", action="store_true", help="play safe defaults without a model (for testing)")
    parser.add_argument("--max-turns", type=int, help="stop after this many turns")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    try:
        bridge = build(load_config(args.config), args.stub, args.config.resolve())
    except (ConfigError, OllamaError) as exc:
        console.error("%s", exc)
        return 2
    console.info("Bridge ready (%s).", bridge.model_name)
    try:
        bridge.run(args.max_turns)
    except KeyboardInterrupt:
        console.info("Stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
