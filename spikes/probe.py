"""Dev tool: evaluate a JS expression or file in the running game.

    python -m spikes.probe "Game.turn"
    python -m spikes.probe @spikes/js/something.js
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from bridge.cdp import GameLink


def main() -> None:
    source = sys.argv[1]
    js = Path(source[1:]).read_text(encoding="utf-8") if source.startswith("@") else source
    value = GameLink().call(js, timeout=60, idempotent=False)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    print(value if isinstance(value, str) else json.dumps(value))


if __name__ == "__main__":
    main()
