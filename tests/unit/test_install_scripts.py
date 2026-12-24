"""install.ps1 / uninstall.ps1 delete things, so their limits are tested against a throwaway profile."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.game_harness import game_pids

ROOT = Path(__file__).resolve().parents[2]
POWERSHELL = shutil.which("powershell")

pytestmark = pytest.mark.skipif(POWERSHELL is None, reason="Windows PowerShell is not available")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    for name in ("install.ps1", "uninstall.ps1", "config.json", "requirements.txt"):
        shutil.copy(ROOT / name, root / name)
    shutil.copytree(ROOT / "mod", root / "mod")
    return root


def mod_folder(profile: Path) -> Path:
    return profile / "Firaxis Games" / "Sid Meier's Civilization VII" / "Mods" / "ollama-opponent"


def run(project: Path, script: str, *args: str) -> subprocess.CompletedProcess[str]:
    assert POWERSHELL
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(project / script), *args],
        env={**os.environ, "LOCALAPPDATA": str(project.parent / "profile")},
        capture_output=True, text=True, timeout=180,
    )


def test_install_will_not_overwrite_a_folder_that_is_not_the_mod(project: Path) -> None:
    target = mod_folder(project.parent / "profile")
    target.mkdir(parents=True)
    (target / "someone-elses.txt").write_text("keep")

    result = run(project, "install.ps1", "-SkipModel")

    assert result.returncode != 0 and "is not this mod" in result.stderr
    assert (target / "someone-elses.txt").read_text() == "keep"
    assert not (project / ".venv").exists()


@pytest.mark.skipif(bool(game_pids()), reason="uninstall.ps1 refuses while Civ VII is running")
def test_uninstall_removes_only_what_the_project_made(project: Path) -> None:
    target = mod_folder(project.parent / "profile")
    shutil.copytree(project / "mod" / "ollama-opponent", target)
    (project / ".venv").mkdir()
    (project / ".venv" / "pyvenv.cfg").write_text("home = nowhere")
    (project / "logs").mkdir()
    (project / "logs" / "ollama-1-20260101-120000.log").write_text("log")
    (project / "logs" / "my-notes.txt").write_text("mine")
    (project / "state").mkdir()
    (project / "state" / "1-2-seat1.json").write_text("{}")
    (project / "state" / "1-2-seat1.history.json").write_text("{}")

    assert run(project, "uninstall.ps1").returncode == 0
    assert not target.exists() and not (project / ".venv").exists()
    assert (project / "logs" / "ollama-1-20260101-120000.log").exists()

    assert run(project, "uninstall.ps1", "-RemoveData").returncode == 0
    assert [p.name for p in (project / "logs").iterdir()] == ["my-notes.txt"]
    assert not (project / "state").exists()
    assert (project / "config.json").exists()
