from __future__ import annotations

from pathlib import Path

from bridge.logger import GameLog


def test_log_is_readable_and_keeps_raw_json_out_unless_asked(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    log.header(model="m")
    log.turn(3, "AGE_ANTIQUITY", "Opening")
    log.thinking("first line\nsecond line")
    log.did("trained Scout in Pella")
    log.debug("reply", {"choices": {}})

    text = log.path.read_text(encoding="utf-8")
    assert log.path.name.startswith("ollama-1-")
    assert "Turn 3 - Antiquity - Opening" in text
    # Soft line breaks are rejoined into one readable paragraph.
    assert "    first line second line\n" in text
    assert "Did: trained Scout in Pella" in text
    assert "choices" not in text
    assert list(tmp_path.iterdir()) == [log.path]


def test_drafted_answers_are_cut_from_thinking_but_reasoning_stays(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    log.thinking('Scout first {cheap, fast}. I will output:\n{\n "choices": {"a": "o1"}\n}\nThat serves the plan.')
    text = log.path.read_text(encoding="utf-8")
    assert "Scout first {cheap, fast}." in text and "That serves the plan." in text
    assert '"choices"' not in text and "(drafted its answer here)" in text


def test_debug_file_is_opt_in_and_announced(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1, log_raw_json=True)
    log.header(model="m")
    log.debug("reply", {"choices": {}})
    assert log.debug_path is not None
    assert log.debug_path.name in log.path.read_text(encoding="utf-8")
    assert "choices" in log.debug_path.read_text(encoding="utf-8")


def test_live_thinking_streams_under_one_header(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    log.live_thinking("first ", "")
    log.live_thinking("thought", "")
    log.live_thinking("", "answer content is not echoed")
    log.finish_live_thinking()
    text = log.path.read_text(encoding="utf-8")
    assert text.count("  Thinking:") == 1
    assert "    first thought\n" in text
    assert "answer content" not in text


def test_live_thinking_flushes_tidy_blocks_before_the_call_returns(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    # Over the flush threshold, so a tidy block lands without finish.
    log.live_thinking("We need to produce\n" * 40, "")
    text = log.path.read_text(encoding="utf-8")
    assert "  Thinking:\n" in text
    assert "We need to produce We need to produce" in text
    assert "    We need to produce\n" not in text
    # Soft breaks are rejoined, but no width is imposed: one paragraph
    # comes out as one long line.
    assert len([ln for ln in text.splitlines() if ln.startswith("    ")]) == 1
    log.finish_live_thinking()


def test_turn_divider_makes_turn_boundaries_visible(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    log.turn(1, "AGE_ANTIQUITY", "Opening")
    log.turn(2, "AGE_ANTIQUITY", "Opening")
    text = log.path.read_text(encoding="utf-8")
    assert text.count("=" * 72) == 4
    assert "Turn 1 - Antiquity - Opening" in text


def test_turn_stats_reports_one_line_per_measure(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    log.turn_stats(elapsed=96.4, prompt_tokens=14512, eval_tokens=8420,
                   eval_duration_ns=96_400_000_000, prompt_eval_duration_ns=12_300_000_000,
                   peak_context=22932, num_ctx=131072)
    text = log.path.read_text(encoding="utf-8")
    assert "  Turn stats:\n" in text
    assert "  elapsed: 96.4s" in text
    assert "  generated: 8420 tokens (87.3 tok/s)" in text
    assert "  prefill 14512 tokens in 12.3s (1179.8 tok/s)" in text
    assert "  context: 22932/131072 tokens used" in text


def test_turn_stats_shows_session_totals(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    log.turn_stats(elapsed=10.0, prompt_tokens=100, eval_tokens=50,
                   eval_duration_ns=1_000_000_000, prompt_eval_duration_ns=100_000_000,
                   session_prompt_tokens=12345, session_eval_tokens=6789)
    text = log.path.read_text(encoding="utf-8")
    assert "  session total: 12345 prompt tokens in, 6789 tokens generated" in text


def test_thinking_is_ascii_fied_and_left_unwrapped(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    long_sentence = ("Wait — the settler is exposed. " * 10).strip()
    log.thinking(long_sentence + " — pick o3.")
    text = log.path.read_text(encoding="utf-8")
    assert "—" not in text and "â€" not in text
    assert "Wait - the settler is exposed." in text
    body = [ln for ln in text.splitlines() if ln.startswith("    ")]
    # No fixed width is imposed: one long line per paragraph, and the
    # terminal wraps it itself.
    assert len(body) == 1 and len(body[0]) > 114


def test_live_flush_holds_back_a_partial_line(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    # Over the flush threshold with no newline yet, then a chunk ending
    # mid-word, then the rest of the word. The flush must not write the
    # partial word alone; it waits for the completed line.
    log.live_thinking("word " * 150, "")
    log.live_thinking("Mas", "")
    log.live_thinking("on here.\n", "")
    log.finish_live_thinking()
    text = log.path.read_text(encoding="utf-8")
    assert "Mason here." in text
    assert not any(ln.strip() == "Mas" for ln in text.splitlines())
    assert text.count("  Thinking:") == 1


def test_said_reflows_and_normalizes(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    log.said("Found the city — keep the scout\nmoving north.")
    text = log.path.read_text(encoding="utf-8")
    assert "  Says: Found the city - keep the scout moving north.\n" in text


def test_live_thinking_never_leaves_a_stray_newline_between_chunks(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    # Simulate chunks arriving one sentence per chunk, each over the flush
    # threshold only once, with a newline inside the chunk text.
    for piece in ["I will pick o3 for the settler. ", "March toward (20,10), ", "nine tiles away.\n", "Next, research."]:
        log.live_thinking(piece, "")
    log.finish_live_thinking()
    text = log.path.read_text(encoding="utf-8")
    assert "    I will pick o3 for the settler. March toward (20,10), nine tiles away. Next, research." in text
