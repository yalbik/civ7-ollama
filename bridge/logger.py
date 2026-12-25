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
        self._live_open = False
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

    def live_thinking(self, thinking_piece: str, content_piece: str) -> None:
        """Write one generated chunk as it lands, so the thought is watchable.

        Thinking pieces are written indented under a single ``Thinking:``
        header opened by the first piece; answer content is not echoed
        (it is logged as ``Says:`` once the call returns). Each write is its
        own append, so a tail of the file shows the reasoning live.
        """
        if not self.log_thinking or not thinking_piece:
            return
        if not self._live_open:
            # One header, then the pieces continue on the same indented
            # line; a piece's own newlines get re-indented below.
            self._write("  Thinking:\n    ")
            self._live_open = True
        self._write(thinking_piece.replace("\n", "\n    "))

    def finish_live_thinking(self) -> None:
        if self._live_open:
            self._write("\n")
            self._live_open = False

    def turn_stats(self, *, elapsed: float, prompt_tokens: int, eval_tokens: int,
                   eval_duration_ns: int, prompt_eval_duration_ns: int,
                   peak_context: int = 0, num_ctx: int | None = None) -> None:
        """One end-of-turn line: wall-clock time and the token tally.

        Speeds come from Ollama's own timers (eval / prompt-eval), so the
        prefill cost stays visible separately from generation. The context
        state is the peak single call (prompt + generation) against the
        configured window. Missing stats (a model that did not report
        them) show as unknown, not as zero.
        """
        speed = (f"{eval_tokens / (eval_duration_ns / 1e9):.1f} tok/s" if eval_duration_ns else "speed unknown")
        prefill = (f"prefill {prompt_tokens} tokens in {prompt_eval_duration_ns / 1e9:.1f}s"
                   f" ({prompt_tokens / (prompt_eval_duration_ns / 1e9):.1f} tok/s)"
                   if prompt_eval_duration_ns else "prefill stats unknown")
        context = f", context {peak_context}/{num_ctx} tokens used" if num_ctx else ""
        self.line(f"Turn stats: {elapsed:.1f}s, {eval_tokens} tokens generated ({speed}), {prefill}{context}")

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
