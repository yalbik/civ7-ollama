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
    assert "    first line\n    second line\n" in text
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


def test_turn_stats_reports_time_tokens_speeds_and_context(tmp_path: Path) -> None:
    log = GameLog(tmp_path, 1)
    log.turn_stats(elapsed=96.4, prompt_tokens=14512, eval_tokens=8420,
                   eval_duration_ns=96_400_000_000, prompt_eval_duration_ns=12_300_000_000,
                   peak_context=22932, num_ctx=131072)
    text = log.path.read_text(encoding="utf-8")
    assert "Turn stats: 96.4s, 8420 tokens generated" in text
    assert "87.3 tok/s" in text
    assert "prefill 14512 tokens in 12.3s (1179.8 tok/s)" in text
    assert "context 22932/131072 tokens used" in text
