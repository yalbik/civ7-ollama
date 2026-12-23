"""One human-readable log per Ollama opponent per game.

Only the model's thinking and bridge-written summaries go in it: never prompts,
state or raw replies (those go to the opt-in ``*-debug.jsonl`` sibling).
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

_LOOKS_LIKE_JSON = re.compile(r'"[^"\n]*"\s*:')


def strip_drafted_json(text: str) -> str:
    """Remove JSON objects a model drafted while thinking; all other words stay as written."""
    out: list[str] = []
    depth = start = kept = 0
    for index, char in enumerate(text):
        if char == "{":
            if not depth:
                start = index
            depth += 1
        elif char == "}" and depth:
            depth -= 1
            if not depth and _LOOKS_LIKE_JSON.search(text, start, index):
                out += [text[kept:start], "(drafted its answer here)"]
                kept = index + 1
    return "".join(out) + text[kept:]


class GameLog:
    def __init__(self, directory: Path, seat: int, *, log_thinking: bool = True, log_raw_json: bool = False,
                 started: dt.datetime | None = None) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        stamp = (started or dt.datetime.now()).strftime("%Y%m%d-%H%M%S")
        self.path = directory / f"ollama-{seat}-{stamp}.log"
        self.log_thinking = log_thinking
        self.debug_path = self.path.with_name(f"ollama-{seat}-{stamp}-debug.jsonl") if log_raw_json else None

    def _write(self, text: str) -> None:
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(text)

    def line(self, text: str) -> None:
        self._write(f"  {' '.join(text.split())}\n")

    def header(self, **facts: Any) -> None:
        self._write(f"Ollama opponent log, started {dt.datetime.now():%Y-%m-%d %H:%M:%S}\n")
        for name, value in facts.items():
            self.line(f"{name.replace('_', ' ')}: {value}")
        if self.debug_path:
            self.line(f"DEBUG: raw JSON is being written to {self.debug_path.name}")

    def turn(self, turn: int, age: str, phase: str) -> None:
        age_name = (age or "").replace("AGE_", "").title()
        self._write(f"\nTurn {turn} - {age_name} - {phase}  ({dt.datetime.now():%H:%M:%S})\n")

    def thinking(self, text: str) -> None:
        if not self.log_thinking or not text.strip():
            return
        indented = "\n".join(f"    {line}" for line in strip_drafted_json(text).strip().splitlines())
        self._write(f"  Thinking:\n{indented}\n")

    def said(self, text: str) -> None:
        if text.strip():
            self.line(f"Says: {text.strip()[:400]}")

    def did(self, text: str) -> None:
        self.line(f"Did: {text}")

    def warning(self, text: str) -> None:
        self.line(f"WARNING: {text}")

    def debug(self, kind: str, data: Any) -> None:
        if self.debug_path:
            with self.debug_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"at": dt.datetime.now().isoformat(), "kind": kind, "data": data}) + "\n")
