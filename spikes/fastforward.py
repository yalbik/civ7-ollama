"""Dev tool: inject agent.js plus the fast-forward driver and report progress until something changes.

    python -m spikes.fastforward [--minutes 20]
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from bridge.agent import GameAgent
from bridge.cdp import GameLinkError

REPORT = """JSON.stringify({turn: typeof Game !== 'undefined' ? Game.turn : null, shell: UI.isInShell(),
  auto: typeof Autoplay !== 'undefined' ? Autoplay.isActive : null,
  pts: typeof Game !== 'undefined' ? [Game.AgeProgressManager.getCurrentAgeProgressionPoints(), Game.AgeProgressManager.getMaxAgeProgressionPoints()] : null,
  blocking: typeof Game !== 'undefined' ? globalThis.__ollama?.blocking(GameContext.localPlayerID) : null,
  local: typeof GameContext !== 'undefined' ? GameContext.localPlayerID : null,
  stats: globalThis.__ffStats,
  screens: [...new Set(Array.from(document.querySelectorAll('*')).map((e) => e.tagName).filter((t) => /^(SCREEN|ENDGAME|AGE-|MAIN-MENU|LOAD|DIPLOMACY-DIALOG)/.test(t)))].slice(0, 8)})"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--minutes", type=float, default=30)
    parser.add_argument("--turns", type=int, default=500)
    parser.add_argument("--explore", action="store_true", help="often pick non-default options")
    parser.add_argument("--manual-after", type=int,
                        help="stop Autoplay at this age progress and play both humans (0: never use Autoplay)")
    parser.add_argument("--prefer", help="regular expression: pick matching options whenever offered")
    args = parser.parse_args()
    agent = GameAgent()
    agent.status()
    link = agent.link
    if args.manual_after != 0:
        link.call("(Autoplay.isActive || (Autoplay.setTurns(%d), Autoplay.setReturnAsPlayer(0),"
                  "Autoplay.setObserveAsPlayer(PlayerIds.OBSERVER_ID), Autoplay.setActive(true)), true)" % args.turns)
    script = Path("spikes/js/fastforward.js").read_text(encoding="utf-8")
    script = script.replace("__EXPLORE__", "true" if args.explore else "false")
    script = script.replace("__PREFER__", f"new RegExp({json.dumps(args.prefer)}, 'i')" if args.prefer else "null")
    print(link.call(script))
    deadline = time.monotonic() + args.minutes * 60
    last_turn, moved = None, time.monotonic()
    while time.monotonic() < deadline:
        time.sleep(20)
        try:
            # A new age reloads the UI and drops the injected scripts.
            if link.call("typeof Game !== 'undefined' && UI.isInGame() && !globalThis.__ff"):
                agent.status()
                link.call(script)
            report = link.call(REPORT)
        except GameLinkError as exc:
            print("link error:", exc, flush=True)
            continue
        print(time.strftime("%H:%M:%S"), report, flush=True)
        data = json.loads(report)
        if args.manual_after and data["auto"] and (data["pts"] or [0])[0] >= args.manual_after:
            link.call("(Autoplay.setActive(false), true)")
            print("autoplay off", flush=True)
        if data["turn"] != last_turn:
            last_turn, moved = data["turn"], time.monotonic()
        if data["shell"] or time.monotonic() - moved > 120:
            break


if __name__ == "__main__":
    main()
