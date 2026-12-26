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
# Live-thinking flush size: enough characters for tidy_thinking to rejoin
# the soft line breaks, small enough that a tail still feels live.
_LIVE_FLUSH_CHARS = 600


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


_LIST_MARKER = re.compile(r"^(?:[-*•]|\d+\.)\s")
# Curly dashes and quotes are common in model prose. They render as "â€" junk
# when a terminal shows the log with the wrong codepage, so normalize them
# to plain ASCII before the text reaches the file.
_ASCIIIFY = str.maketrans({
    "—": " - ", "–": " - ", "―": " - ", "−": "-", "…": "...",
    "“": '"', "”": '"', "‘": "'", "’": "'", "«": '"', "»": '"',
    "•": "-", " ": " ", " ": " ", " ": " ",
})
# Long paragraphs wrap at this width so a tail looks like prose, not one
# huge line; blank lines between paragraphs still separate the sections.
_WRAP = 110


def _wrap_paragraph(paragraph: str) -> str:
    lines: list[str] = []
    current = ""
    for word in paragraph.split():
        if current and len(current) + 1 + len(word) > _WRAP:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}" if current else word
    if current:
        lines.append(current)
    return "\n".join(lines)


def tidy_thinking(text: str) -> str:
    """Reflow raw model thinking into readable paragraphs.

    Models stream one sentence per line and sprinkle bare newlines mid
    sentence. Collapse soft line breaks into spaces; blank lines and list
    markers start a new paragraph. The result reads like prose instead of
    a wall of one-line paragraphs. Long paragraphs wrap at ``_WRAP``
    columns so a terminal tail stays readable.
    """
    paragraphs: list[str] = []
    current: list[str] = []

    def flush() -> None:
        if current:
            paragraphs.append(" ".join(current))
            current.clear()

    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if not line:
            flush()
        elif _LIST_MARKER.match(line):
            flush()
            current.append(line)
        else:
            current.append(line)
    flush()
    return "\n\n".join(_wrap_paragraph(" ".join(p.translate(_ASCIIIFY).split())) for p in paragraphs)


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
        self._write(f"\n{'=' * 72}\n"
                    f"Turn {turn} - {age_name} - {phase}  ({dt.datetime.now():%H:%M:%S})\n"
                    f"{'=' * 72}\n")

    def _thinking_block(self, text: str) -> str:
        """One tidy Thinking block: header, then reflowed paragraphs."""
        tidied = tidy_thinking(strip_drafted_json(text)).strip()
        if not tidied:
            return ""
        body = "\n".join(("    " + line) if line else "" for line in tidied.split("\n"))
        return f"  Thinking:\n{body}\n"

    def thinking(self, text: str) -> None:
        if not self.log_thinking or not text.strip():
            return
        block = self._thinking_block(text)
        if block:
            self._write(block)

    def live_thinking(self, thinking_piece: str, content_piece: str) -> None:
        """Accumulate generated chunks and flush a tidy block as it grows.

        Pieces are reflowed by ``tidy_thinking`` before they reach the
        file, so the log never shows the raw one-sentence-per-line stream.
        Flushing every ``_LIVE_FLUSH_CHARS`` keeps the thought watchable
        in a tail while still letting ``tidy_thinking`` join the soft line
        breaks. Answer content is not echoed (it is logged as ``Says:``
        once the call returns).
        """
        if not self.log_thinking or not thinking_piece:
            return
        if not self._live_open:
            self._live_open = True
            self._live_buffer: list[str] = []
            self._live_wrote_header = False
        self._live_buffer.append(thinking_piece)
        if len("".join(self._live_buffer)) >= _LIVE_FLUSH_CHARS:
            self._flush_live()

    def _flush_live(self, final: bool = False) -> None:
        if not self._live_open:
            return
        pending = "".join(self._live_buffer)
        if not final:
            # Hold back the partial line at the end of the stream: flushing
            # it now would split a sentence across flushes ("...Mason\n
            # ry, ...") and leave a stray newline in the middle of a word.
            # The next flush carries it with the rest of its line.
            cut = pending.rfind("\n")
            if cut < 0:
                return
            pending, tail = pending[:cut + 1], pending[cut + 1:]
            if not tail.strip():
                self._live_buffer = []
            else:
                self._live_buffer = [tail]
        else:
            self._live_buffer = []
        tidied = tidy_thinking(strip_drafted_json(pending)).strip()
        if tidied:
            body = "\n".join(("    " + line) if line else "" for line in tidied.split("\n"))
            header = "" if self._live_wrote_header else "  Thinking:\n"
            self._write(f"{header}{body}\n")
            self._live_wrote_header = True

    def finish_live_thinking(self) -> None:
        if not self._live_open:
            return
        self._flush_live(final=True)
        self._live_open = False
        self._live_buffer = []

    def turn_stats(self, *, elapsed: float, prompt_tokens: int, eval_tokens: int,
                   eval_duration_ns: int, prompt_eval_duration_ns: int,
                   peak_context: int = 0, num_ctx: int | None = None,
                   session_prompt_tokens: int = 0, session_eval_tokens: int = 0) -> None:
        """End-of-turn stats, one labeled line per measure.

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
        self.line(f"Turn stats:")
        self.line(f"  elapsed: {elapsed:.1f}s")
        self.line(f"  generated: {eval_tokens} tokens ({speed})")
        self.line(f"  {prefill}")
        if num_ctx:
            self.line(f"  context: {peak_context}/{num_ctx} tokens used")
        if session_prompt_tokens or session_eval_tokens:
            self.line(f"  session total: {session_prompt_tokens} prompt tokens in, "
                      f"{session_eval_tokens} tokens generated")

    def said(self, text: str) -> None:
        if text.strip():
            self.line(f"Says: {tidy_thinking(text)}")

    def did(self, text: str) -> None:
        self.line(f"Did: {text}")

    def warning(self, text: str) -> None:
        self.line(f"WARNING: {text}")

    def debug(self, kind: str, data: Any) -> None:
        if self.debug_path:
            with self.debug_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"at": dt.datetime.now().isoformat(), "kind": kind, "data": data}) + "\n")
