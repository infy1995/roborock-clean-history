"""The WSL test script runs pytest from a fresh copy outside the repository."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "wsl_test.sh"
# Stands in for the venv's python: records where and how pytest would run.
FAKE_PYTHON = """#!/usr/bin/env bash
pwd > "$HOME/cwd"
printf '%s\n' "$@" > "$HOME/args"
git ls-files > "$HOME/tracked"
exit 7
"""
NOT_COPIED = (
    ".git/marker",
    ".superpowers/notes.md",
    ".claude/settings.json",
    ".venv/pyvenv.cfg",
    "card/node_modules/dep/index.js",
    "card/coverage/lcov.info",
    "card/dist/bundle.js",
    "pkg/__pycache__/mod.pyc",
    ".pytest_cache/state",
    ".ruff_cache/state",
    ".mypy_cache/state",
    ".coverage",
    "dev/config/home-assistant.db",
)
COPIED = (
    "pkg/mod.py",
    "tests/test_x.py",
    "dev/config/configuration.yaml",
    "requirements_test.txt",
)


def _write(path: Path, text: str = "x\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _files(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


@pytest.fixture
def checkout(tmp_path: Path) -> tuple[Path, Path]:
    """A fake repository and a home directory with a fake venv."""
    repo = tmp_path / "repo"
    home = tmp_path / "home"
    for name in (*COPIED, *NOT_COPIED):
        _write(repo / name)
    _write(
        repo / ".gitignore",
        ".venv/\n__pycache__/\ndev/config/*\n!dev/config/configuration.yaml\n",
    )
    (repo / "scripts").mkdir()
    shutil.copy(SCRIPT, repo / "scripts" / SCRIPT.name)
    python = home / ".venvs" / "roborock-dashboard" / "bin" / "python"
    _write(python, FAKE_PYTHON)
    python.chmod(0o755)
    return repo, home


def _run(repo: Path, home: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    env = {k: v for k, v in os.environ.items() if k not in ("REFRESH",)}
    env["HOME"] = str(home)
    # A caller working in a worktree may export these; the real index must
    # stay untouched.
    env["GIT_DIR"] = str(repo / ".git-of-caller")
    env["GIT_WORK_TREE"] = str(repo)
    return subprocess.run(
        ["bash", str(repo / "scripts" / SCRIPT.name), *args],
        env=env,
        capture_output=True,
        check=False,
    )


def test_runs_pytest_from_a_fresh_copy(checkout: tuple[Path, Path]) -> None:
    """Arguments and the exit code pass through; the repository is not written."""
    repo, home = checkout
    before = _files(repo)
    copy = home / ".cache" / "wsl-builds" / "roborock-dashboard-py"

    result = _run(repo, home, "tests/test_x.py", "-k", "a b")

    assert result.returncode == 7, result.stderr
    assert (home / "cwd").read_text().strip() == str(copy.resolve())
    args = (home / "args").read_text().splitlines()
    assert args[:2] == ["-m", "pytest"]
    assert args[-3:] == ["tests/test_x.py", "-k", "a b"]
    for name in COPIED:
        assert (copy / name).is_file(), name
    for name in NOT_COPIED:
        assert not (copy / name).exists(), name
    tracked = (home / "tracked").read_text().splitlines()
    assert set(COPIED) <= set(tracked)
    assert _files(repo) == before


def test_deleted_file_is_gone_from_the_next_copy(
    checkout: tuple[Path, Path],
) -> None:
    """Nothing survives from an earlier run."""
    repo, home = checkout
    copy = home / ".cache" / "wsl-builds" / "roborock-dashboard-py"
    _run(repo, home)
    assert (copy / "pkg" / "mod.py").is_file()
    (repo / "pkg" / "mod.py").unlink()

    _run(repo, home)

    assert not (copy / "pkg" / "mod.py").exists()
    assert "pkg/mod.py" not in (home / "tracked").read_text().splitlines()


@pytest.mark.parametrize("workflow", ["ci.yml", "release.yml"])
def test_workflows_cache_the_pip_packages(workflow: str) -> None:
    """Both workflows that install the pins cache them, keyed on the pin file."""
    text = (SCRIPT.parent.parent / ".github" / "workflows" / workflow).read_text(
        encoding="utf-8"
    )
    setup = text.split("actions/setup-python@", 1)[1].split("- name:", 1)[0]
    assert "cache: pip" in setup
    assert "cache-dependency-path: requirements_test.txt" in setup
