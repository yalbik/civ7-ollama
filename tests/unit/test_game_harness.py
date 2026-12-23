"""The harness touches the user's saves and settings, so its file handling is tested without the game."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests import game_harness
from tests.game_harness import GameHarness, HarnessError, backup_tree, restore_tree, set_app_option


def test_set_app_option_uncomments_default_and_keeps_line_endings() -> None:
    text = "[Debug]\r\n;EnableTuner -1\r\n;UIDebugger 1\r\n"
    assert set_app_option(text, "EnableTuner", "1") == "[Debug]\r\nEnableTuner 1\r\n;UIDebugger 1\r\n"


def test_set_app_option_prefers_the_active_line_over_a_commented_one() -> None:
    text = "[Debug]\n;EnableTuner -1\nEnableTuner 0\n"
    assert set_app_option(text, "EnableTuner", "1") == "[Debug]\n;EnableTuner -1\nEnableTuner 1\n"


def test_restore_undoes_rotated_autosaves(tmp_path: Path) -> None:
    saves, backup = tmp_path / "Saves", tmp_path / "backup"
    auto = saves / "Hotseat" / "auto"
    auto.mkdir(parents=True)
    (auto / "AutoSave_0001").write_bytes(b"users game")
    (saves / "Manual").write_bytes(b"keep me")
    hashes = backup_tree(saves, backup)

    (auto / "AutoSave_0001").write_bytes(b"test game")
    (auto / "AutoSave_0002").write_bytes(b"test game")
    (saves / "Manual").unlink()
    (saves / "Single").mkdir()
    (saves / "Single" / "new").write_bytes(b"test game")

    report = restore_tree(saves, backup, hashes)

    assert (auto / "AutoSave_0001").read_bytes() == b"users game"
    assert (saves / "Manual").read_bytes() == b"keep me"
    assert not (auto / "AutoSave_0002").exists()
    assert not (saves / "Single").exists()
    assert report == {
        "removed": ["Hotseat/auto/AutoSave_0002", "Single/new"],
        "restored": ["Hotseat/auto/AutoSave_0001", "Manual"],
    }


def test_refusing_a_stale_run_does_not_overwrite_newer_user_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(game_harness, "game_pids", lambda: set())
    app_dir = tmp_path / "app"
    app_dir.mkdir()
    (app_dir / "AppOptions.txt").write_bytes(b"newer settings")
    harness = GameHarness(run_root=tmp_path / "run", app_dir=app_dir, saves_dir=tmp_path / "Saves")
    harness.run_root.mkdir()
    harness.manifest_path.write_text('{"run_dir": "stale"}', encoding="utf-8")

    with pytest.raises(HarnessError, match="did not tear down"), harness:
        pass

    assert harness.manifest_path.exists()
    assert (app_dir / "AppOptions.txt").read_bytes() == b"newer settings"
