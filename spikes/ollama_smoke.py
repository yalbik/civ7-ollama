"""Phase 0.3 Ollama smoke: thinking + schema-constrained output at num_ctx 262144."""

from __future__ import annotations

import json
import time
import urllib.request
from typing import Any

BASE = "http://127.0.0.1:11434"
MODEL = "muse-glimmer-1.5:latest"
SCHEMA = {
    "type": "object",
    "properties": {
        "actions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"type": {"enum": ["set_production", "end_turn"]}, "choice": {"type": "string"}},
                "required": ["type", "choice"],
            },
        }
    },
    "required": ["actions"],
}


def post(path: str, body: dict[str, Any]) -> Any:
    request = urllib.request.Request(BASE + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.load(response)


def get(path: str) -> Any:
    with urllib.request.urlopen(BASE + path, timeout=30) as response:
        return json.load(response)


def main() -> None:
    started = time.monotonic()
    reply = post("/api/chat", {
        "model": MODEL,
        "stream": False,
        "think": "high",
        "format": SCHEMA,
        "keep_alive": "30m",
        "options": {"num_ctx": 262144, "temperature": 0.3},
        "messages": [{"role": "user", "content": (
            "Civilization VII turn 1. Capital can build: UNIT_SCOUT (3 turns), UNIT_WARRIOR (4 turns). "
            "Return one set_production action choosing from that menu.")}],
    })
    message = reply["message"]
    content = json.loads(message["content"])
    print(json.dumps({
        "seconds": round(time.monotonic() - started, 1),
        "thinking_chars": len(message.get("thinking") or ""),
        "thinking_head": (message.get("thinking") or "")[:300],
        "content": content,
        "prompt_eval_count": reply.get("prompt_eval_count"),
        "eval_count": reply.get("eval_count"),
        "ollama_version": get("/api/version"),
        "ps": get("/api/ps"),
    }, indent=1))


if __name__ == "__main__":
    main()
