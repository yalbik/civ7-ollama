"""Dev tool: restart the held game as a fresh, fast hotseat game, ready for spikes.fastforward.

    python -m spikes.new_game [--age AGE_ANTIQUITY] [--seed 4242] [--difficulty DIFFICULTY_SETTLER]
"""

from __future__ import annotations

import argparse
import time

from bridge.cdp import GameLink, GameLinkError


def wait(link: GameLink, condition: str, timeout: float = 240) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if link.call(condition):
                return
        except GameLinkError:
            pass
        time.sleep(1)
    raise SystemExit(f"timed out waiting for {condition}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--speed", default="GAMESPEED_ONLINE")
    parser.add_argument("--age", default="AGE_ANTIQUITY")
    parser.add_argument("--length", default="AGE_LENGTH_ABBREVIATED")
    parser.add_argument("--difficulty", default="DIFFICULTY_SETTLER")
    parser.add_argument("--seed", type=int, default=4242)
    args = parser.parse_args()
    link = GameLink()
    if not link.call("UI.isInShell()"):
        link.call("(engine.call('exitToMainMenu'), true)", idempotent=False)
    wait(link, "UI.isInShell() && !!document.querySelector('main-menu')")
    time.sleep(3)
    settings = {
        "MapSize": "MAPSIZE_TINY", "GameSpeeds": args.speed, "AgeLength": args.length, "Age": args.age,
        "Difficulty": args.difficulty, "IndependentHostility": "INDEPENDENT_HOSTILITY_FRIENDLY",
    }
    setters = "".join(f"GameSetup.setGameParameterValue('{k}', '{v}'), " for k, v in settings.items())
    link.call(
        f"(Configuration.editGame().reset(GameModeTypes.HOTSEAT), {setters}"
        f"GameSetup.setGameParameterValue('GameRandomSeed', {args.seed}), "
        f"GameSetup.setGameParameterValue('MapRandomSeed', {args.seed + 1}), "
        "Network.hostMultiplayerGame(ServerType.SERVER_TYPE_HOTSEAT), true)", idempotent=False)
    wait(link, "!!document.querySelector('screen-mp-lobby')")
    link.call("(Configuration.editPlayer(1).setSlotStatus(SlotStatus.SS_TAKEN), true)")
    time.sleep(2)
    link.call("(Network.toggleLocalPlayerStartReady(), true)", idempotent=False)
    wait(link, "UI.isInGame() && UI.getGameLoadingState() >= 6")
    link.call("(UI.getGameLoadingState() === 6 && UI.notifyUIReady(), true)")
    wait(link, "UI.getGameLoadingState() === 8")
    print("game ready")


if __name__ == "__main__":
    main()
