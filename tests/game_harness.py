"""Civ VII lifecycle harness: the only code allowed to start or kill the game (spec §9).

Safety rules:
* refuses to run while a Civ 7 process already exists (unless adopting);
* kills only process IDs that appeared after its own launch;
* snapshots AppOptions.txt and the whole Saves tree before launching and
  restores both byte-for-byte afterwards, so the user's autosaves survive
  being rotated by test games;
* a run that died without tearing down must be restored explicitly with
  ``python -m tests.game_harness recover``.

The launch/quit approach follows petershk/civ7-autopilot (MIT).
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import msvcrt
import os
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path
from typing import IO, Any

from bridge.cdp import DEFAULT_PORT as UI_DEBUGGER_PORT
from bridge.cdp import GameLink, GameLinkError

APPID = "1295660"
GAME_FOLDER = "Sid Meier's Civilization VII"
TUNER_PORT = 4318  # not used by the bridge; teardown still waits for it to close
# Files the game rewrites while running; restored so test runs never change user settings.
USER_OPTION_FILES = (
    "AppOptions.txt",
    "UserOptions.txt",
    "TutorialOptions.txt",
    "SavePreferencesOptions.txt",
    "GraphicsOptions.txt",
    "Mods.sqlite",  # the game registers installed mods here
)


class HarnessError(Exception):
    pass


# ----------------------------------------------------------------- pure helpers
def set_app_option(text: str, key: str, value: str) -> str:
    """Return AppOptions text with ``key value`` active, preserving line endings."""
    pattern = re.compile(rf"^[ \t]*;?[ \t]*{re.escape(key)}[ \t]+[^\r\n]*", re.MULTILINE)
    # Prefer an already-active line, otherwise uncomment the documented default.
    active = re.compile(rf"^[ \t]*{re.escape(key)}[ \t]+[^\r\n]*", re.MULTILINE)
    target = active if active.search(text) else pattern
    if target.search(text):
        return target.sub(lambda _m: f"{key} {value}", text, count=1)
    newline = "\r\n" if "\r\n" in text else "\n"
    if "[Debug]" in text:
        return text.replace("[Debug]", f"[Debug]{newline}{key} {value}", 1)
    return f"{text}{newline}[Debug]{newline}{key} {value}{newline}"


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def tree_hashes(root: Path) -> dict[str, str]:
    if not root.exists():
        return {}
    return {p.relative_to(root).as_posix(): file_hash(p) for p in root.rglob("*") if p.is_file()}


def backup_tree(source: Path, backup: Path) -> dict[str, str]:
    backup.mkdir(parents=True, exist_ok=True)
    if source.exists():
        shutil.copytree(source, backup, dirs_exist_ok=True)
    hashes = tree_hashes(backup)
    if hashes != tree_hashes(source):
        raise HarnessError(f"backup of {source} does not match the original; refusing to continue")
    return hashes


def restore_tree(source: Path, backup: Path, hashes: dict[str, str]) -> dict[str, list[str]]:
    """Make ``source`` identical to the snapshot taken by :func:`backup_tree`."""
    removed: list[str] = []
    restored: list[str] = []
    current = tree_hashes(source)
    for name in current.keys() - hashes.keys():
        (source / name).unlink()
        removed.append(name)
    for name, digest in hashes.items():
        if current.get(name) != digest:
            (source / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup / name, source / name)
            restored.append(name)
    if source.exists():
        kept = {p.relative_to(backup).as_posix() for p in backup.rglob("*") if p.is_dir()}
        for directory in sorted((p for p in source.rglob("*") if p.is_dir()), reverse=True):
            if directory.relative_to(source).as_posix() not in kept and not any(directory.iterdir()):
                directory.rmdir()
    if tree_hashes(source) != hashes:
        raise HarnessError(f"restore of {source} is not byte-identical; backup kept at {backup}")
    return {"removed": sorted(removed), "restored": sorted(restored)}


def parse_tasklist(output: str) -> dict[int, str]:
    processes: dict[int, str] = {}
    for row in csv.reader(io.StringIO(output)):
        if len(row) >= 2 and row[1].isdigit():
            processes[int(row[1])] = row[0]
    return processes


# ------------------------------------------------------------------ environment
def list_processes() -> dict[int, str]:
    result = subprocess.run(
        ["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace", check=True
    )
    return parse_tasklist(result.stdout)


def processes_matching(prefix: str) -> set[int]:
    return {pid for pid, name in list_processes().items() if name.lower().startswith(prefix.lower())}


def game_pids() -> set[int]:
    return processes_matching("Civ7_")


def port_open(port: int, host: str = "127.0.0.1") -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def _registry_value(key: str, name: str) -> str:
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
        return str(winreg.QueryValueEx(handle, name)[0])


def steam_executable() -> Path:
    path = Path(_registry_value(r"Software\Valve\Steam", "SteamExe"))
    if not path.is_file():
        raise HarnessError(f"SteamExe from the registry does not exist: {path}")
    return path


def documents_folder() -> Path:
    raw = _registry_value(r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders", "Personal")
    return Path(os.path.expandvars(raw))


def app_data_folder() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "Firaxis Games" / GAME_FOLDER


def saves_folder() -> Path:
    return documents_folder() / "My Games" / GAME_FOLDER / "Saves"


def default_run_root() -> Path:
    # Outside the repository: it holds copies of the user's saves.
    return Path(os.environ["LOCALAPPDATA"]) / "ollama-civ7-harness"


# ---------------------------------------------------------------------- harness
class GameHarness:
    def __init__(
        self,
        *,
        app_options: dict[str, str] | None = None,
        launch_args: tuple[str, ...] = (),
        adopt: bool = False,
        launch_timeout: float = 300.0,
        run_root: Path | None = None,
        app_dir: Path | None = None,
        saves_dir: Path | None = None,
        mod_source: Path | None = None,
    ) -> None:
        self.app_options = {"UIDebugger": "1"} if app_options is None else app_options
        self.mod_source = mod_source
        self.launch_args = launch_args
        self.adopt = adopt
        self.launch_timeout = launch_timeout
        self.run_root = run_root or default_run_root()
        self.app_dir = app_dir or app_data_folder()
        self.saves_dir = saves_dir or saves_folder()
        self.link = GameLink()
        self.launched = False
        self.report: dict[str, Any] = {}
        self._lock_file: IO[str] | None = None
        self._pids: set[int] = set()
        self._reporters_before: set[int] = set()
        self._prepared = False  # True only once *this* run has written the manifest

    @property
    def app_options_path(self) -> Path:
        return self.app_dir / "AppOptions.txt"

    @property
    def manifest_path(self) -> Path:
        return self.run_root / "active-run.json"

    def __enter__(self) -> GameHarness:
        try:
            self.start()
        except BaseException:
            self.teardown()
            raise
        return self

    def __exit__(self, *_exc: object) -> None:
        self.teardown()

    def _acquire_lock(self) -> None:
        self.run_root.mkdir(parents=True, exist_ok=True)
        handle = (self.run_root / "harness.lock").open("a+")
        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            handle.close()
            raise HarnessError("another game harness is already running") from exc
        self._lock_file = handle

    def _release_lock(self) -> None:
        if self._lock_file is not None:
            self._lock_file.seek(0)
            msvcrt.locking(self._lock_file.fileno(), msvcrt.LK_UNLCK, 1)
            self._lock_file.close()
            self._lock_file = None

    def start(self) -> None:
        self._acquire_lock()
        if self.adopt:
            if not game_pids():
                raise HarnessError("--adopt-running-game was given but no Civ 7 process is running")
            self.wait_ready(require_shell=False)
            return
        if game_pids():
            raise HarnessError("Civ 7 is already running; close it or pass --adopt-running-game")
        if self.manifest_path.exists():
            raise HarnessError(
                f"a previous run did not tear down ({self.manifest_path}); "
                "run: python -m tests.game_harness recover"
            )
        if port_open(UI_DEBUGGER_PORT):
            raise HarnessError(f"port {UI_DEBUGGER_PORT} is already in use")
        self._prepare_user_files()
        self._reporters_before = processes_matching("FiraxisCrashReporter")
        self._launch()
        self.wait_ready()

    def _prepare_user_files(self) -> None:
        run_dir = self.run_root / "runs" / dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        run_dir.mkdir(parents=True)
        option_files = [name for name in USER_OPTION_FILES if (self.app_dir / name).is_file()]
        for name in option_files:
            shutil.copy2(self.app_dir / name, run_dir / name)
        original = self.app_options_path.read_bytes()
        hashes = backup_tree(self.saves_dir, run_dir / "Saves")
        manifest = {
            "run_dir": str(run_dir),
            "saves_dir": str(self.saves_dir),
            "save_hashes": hashes,
            "option_files": option_files,
        }
        if self.mod_source is not None:
            target = self.app_dir / "Mods" / self.mod_source.name
            manifest["mod"] = {"dir": str(target), "existed": target.exists(),
                               "hashes": backup_tree(target, run_dir / "Mod")}
        self.manifest_path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
        self._prepared = True
        if self.mod_source is not None:
            shutil.copytree(self.mod_source, self.app_dir / "Mods" / self.mod_source.name, dirs_exist_ok=True)
        tutorial = self.app_dir / "TutorialOptions.txt"
        if tutorial.name in option_files:
            # Advisor warnings and tutorial callouts would cover the game being watched.
            tips = set_app_option(tutorial.read_bytes().decode("latin-1"), "TutorialLevel", "0")
            tutorial.write_bytes(tips.encode("latin-1"))
        text = original.decode("latin-1")
        for key, value in self.app_options.items():
            text = set_app_option(text, key, value)
        self.app_options_path.write_bytes(text.encode("latin-1"))

    def _launch(self) -> None:
        command = [str(steam_executable()), "-applaunch", APPID, *self.launch_args]
        self.launched = True
        subprocess.Popen(command)
        started = time.monotonic()
        asked_again = False
        while not (pids := game_pids()):
            elapsed = time.monotonic() - started
            if elapsed > 120:
                raise HarnessError("Steam did not start Civ 7 within 120 s (is a Steam dialog open?)")
            if elapsed > 60 and not asked_again:
                asked_again = True
                subprocess.Popen(command)
            time.sleep(2)
        self._pids = pids
        self.report["launch_seconds"] = round(time.monotonic() - started, 1)

    def wait_ready(self, require_shell: bool = True) -> None:
        """Gate on the debugger port and a probe eval; never on a fixed sleep."""
        probe = (
            "typeof UI!=='undefined' && UI.isInShell() && !!document.querySelector('main-menu')"
            if require_shell
            else "typeof UI!=='undefined'"
        )
        started = time.monotonic()
        self.wait_for(probe, self.launch_timeout, "the game to be ready")
        self.report["ready_seconds"] = round(time.monotonic() - started, 1)

    def wait_for(self, condition: str, timeout: float, what: str) -> None:
        """Poll a JavaScript condition until it is true."""
        deadline = time.monotonic() + timeout
        last_error = "condition stayed false"
        while time.monotonic() < deadline:
            if self.launched:
                current = game_pids()
                if not current:
                    raise HarnessError(f"Civ 7 exited while waiting for {what}")
                self._pids |= current
            if port_open(UI_DEBUGGER_PORT):
                try:
                    if self.link.call(condition, timeout=10) is True:
                        return
                    last_error = "condition stayed false"
                except GameLinkError as exc:
                    last_error = str(exc)
            else:
                last_error = f"port {UI_DEBUGGER_PORT} is not open"
            time.sleep(1)
        raise HarnessError(f"timed out after {timeout:.0f} s waiting for {what}: {last_error}")

    def host_lobby(
        self, *, map_size: str = "MAPSIZE_TINY", game_seed: int = 4242, map_seed: int = 4243
    ) -> None:
        """From the main menu, host a hotseat lobby with fixed settings."""
        # Same calls the game's own create-game screen makes. The difficulty is above King
        # because at King or lower the game opens its "Choose your advisors" popup on turn 4,
        # whatever the tutorial setting, and that covers the screen.
        self.link.call(
            "Configuration.editGame().reset(GameModeTypes.HOTSEAT);"
            f"GameSetup.setGameParameterValue('MapSize', '{map_size}');"
            "GameSetup.setGameParameterValue('Difficulty', 'DIFFICULTY_EMPEROR');"
            f"GameSetup.setGameParameterValue('GameRandomSeed', {int(game_seed)});"
            f"GameSetup.setGameParameterValue('MapRandomSeed', {int(map_seed)});"
            "Network.hostMultiplayerGame(ServerType.SERVER_TYPE_HOTSEAT)",
            idempotent=False,
        )
        self.wait_for("!!document.querySelector('screen-mp-lobby')", 60, "the hotseat lobby")

    def begin_game(self) -> None:
        """Ready up in the lobby and press Begin Game."""
        self.link.call("(Network.toggleLocalPlayerStartReady(), true)", idempotent=False)
        self.wait_for("UI.isInGame() && UI.getGameLoadingState() >= 6", 300, "the game to load")
        self.link.call("(UI.getGameLoadingState() === 6 && UI.notifyUIReady(), true)")
        self.wait_for("UI.getGameLoadingState() === 8", 120, "the game to start")

    def start_hotseat(
        self, *, map_size: str = "MAPSIZE_TINY", game_seed: int = 4242, map_seed: int = 4243
    ) -> None:
        """From the main menu, create a two-human hotseat game and press Begin Game."""
        started = time.monotonic()
        self.host_lobby(map_size=map_size, game_seed=game_seed, map_seed=map_seed)
        self.link.call("(Configuration.editPlayer(1).setSlotStatus(SlotStatus.SS_TAKEN), true)")
        self.wait_for("Configuration.getPlayer(1).isHuman", 30, "player 1 to become human")
        self.begin_game()
        self.report["setup_seconds"] = round(time.monotonic() - started, 1)

    def teardown(self) -> None:
        """Unconditionally stop what we launched and restore user files."""
        try:
            if self.launched:
                self._stop_game()
                self._restore_user_files()
                self.launched = False
            elif self._prepared and not game_pids():
                # Failed between preparing files and launching. A stale manifest from an
                # earlier run is never restored here; that needs an explicit ``recover``.
                self._restore_user_files()
            self._prepared = False
        finally:
            self._release_lock()

    def _stop_game(self) -> None:
        try:
            self.link.call("(engine.call('exitToDesktop'), true)", timeout=5, idempotent=False)
        except GameLinkError:
            pass
        self.report["graceful_exit"] = self._wait_gone(30)
        if not self.report["graceful_exit"]:
            self._kill((self._pids | game_pids()) & game_pids())
        self._kill(processes_matching("FiraxisCrashReporter") - self._reporters_before)
        if not self._wait_gone(60):
            raise HarnessError("Civ 7 process or port still present after kill; user files left as they are")

    @staticmethod
    def _kill(pids: set[int]) -> None:
        for pid in pids:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, check=False)

    def _wait_gone(self, timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not game_pids() and not port_open(TUNER_PORT) and not port_open(UI_DEBUGGER_PORT):
                return True
            time.sleep(1)
        return False

    def _restore_user_files(self) -> None:
        if not self.manifest_path.exists():
            return
        time.sleep(2)  # the game writes option files while exiting
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        run_dir = Path(manifest["run_dir"])
        for name in manifest["option_files"]:
            shutil.copyfile(run_dir / name, self.app_dir / name)
        if mod := manifest.get("mod"):
            target = Path(mod["dir"])
            if mod["existed"]:
                restore_tree(target, run_dir / "Mod", mod["hashes"])
            elif target.exists():
                shutil.rmtree(target)
        self.report["saves"] = restore_tree(
            Path(manifest["saves_dir"]), run_dir / "Saves", manifest["save_hashes"]
        )
        self.report["app_options_restored"] = (
            self.app_options_path.read_bytes() == (run_dir / "AppOptions.txt").read_bytes()
        )
        self.manifest_path.unlink()
        self._prune_runs(run_dir.parent, keep=5)

    @staticmethod
    def _prune_runs(runs: Path, keep: int) -> None:
        for old in sorted(p for p in runs.iterdir() if p.is_dir())[:-keep]:
            shutil.rmtree(old, ignore_errors=True)

    def recover(self) -> None:
        self._acquire_lock()
        try:
            if game_pids():
                raise HarnessError("close Civ 7 before recovering")
            self._restore_user_files()
        finally:
            self._release_lock()


def hold(harness: GameHarness, minutes: float) -> None:
    """Keep a harness-owned game up for probing until the stop file appears."""
    stop = harness.run_root / "stop"
    stop.unlink(missing_ok=True)
    with harness:
        print(json.dumps({"ready": True, **harness.report}), flush=True)
        deadline = time.monotonic() + minutes * 60
        while not stop.exists() and time.monotonic() < deadline and game_pids():
            time.sleep(2)
    stop.unlink(missing_ok=True)
    print(json.dumps(harness.report), flush=True)


def cycle(count: int) -> int:
    """Spike 0.5 checkpoint: launch, ready, hotseat setup + Begin Game, teardown, verify."""
    probe = GameHarness()
    before_options = file_hash(probe.app_options_path)
    before_saves = tree_hashes(probe.saves_dir)
    clean = True
    for number in range(1, count + 1):
        with GameHarness() as harness:
            harness.start_hotseat()
        outcome = {
            "cycle": number,
            "game_processes_left": sorted(game_pids()),
            "debug_ports_open": [p for p in (TUNER_PORT, UI_DEBUGGER_PORT) if port_open(p)],
            "app_options_identical": file_hash(probe.app_options_path) == before_options,
            "saves_identical": tree_hashes(probe.saves_dir) == before_saves,
            **harness.report,
        }
        print(json.dumps(outcome), flush=True)
        clean = clean and not outcome["game_processes_left"] and not outcome["debug_ports_open"]
        clean = clean and outcome["app_options_identical"] and outcome["saves_identical"]
        clean = clean and outcome["graceful_exit"]
    print(f"{'PASS' if clean else 'FAIL'}: {count} cycle(s)")
    return 0 if clean else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["cycle", "hold", "stop", "recover"])
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--minutes", type=float, default=60.0)
    args = parser.parse_args(argv)
    if args.command == "stop":
        (default_run_root() / "stop").touch()
        return 0
    if args.command == "hold":
        hold(GameHarness(), args.minutes)
        return 0
    if args.command == "recover":
        harness = GameHarness()
        harness.recover()
        print(json.dumps(harness.report, indent=1))
        return 0
    return cycle(args.count)


if __name__ == "__main__":
    raise SystemExit(main())
