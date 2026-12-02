import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

import pytest
import version_changed

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "scripts" / "version_changed.py"
MANIFEST = "custom_components/roborock_clean_history/manifest.json"
ZERO = "0" * 40


def manifest(version: str) -> str:
    return json.dumps({"domain": "x", "version": version})


def test_changed_version_is_returned():
    assert version_changed.version_changed(manifest("0.1.0"), manifest("0.2.0")) == (
        "0.2.0"
    )


def test_unchanged_version_returns_none():
    before = json.dumps({"version": "0.1.0", "name": "a"})
    after = json.dumps({"version": "0.1.0", "name": "b"})
    assert version_changed.version_changed(before, after) is None


def test_new_file_returns_the_version():
    assert version_changed.version_changed(None, manifest("0.1.0")) == "0.1.0"


def test_malformed_previous_manifest_counts_as_new():
    assert version_changed.version_changed("{not json", manifest("0.1.0")) == "0.1.0"


def test_previous_manifest_without_version_counts_as_new():
    assert version_changed.version_changed("{}", manifest("0.1.0")) == "0.1.0"


def test_previous_manifest_that_is_not_an_object_counts_as_new():
    assert version_changed.version_changed("[1]", manifest("0.1.0")) == "0.1.0"


def test_malformed_new_manifest_returns_none():
    assert version_changed.version_changed(manifest("0.1.0"), "{not json") is None


def test_new_manifest_without_version_returns_none():
    assert version_changed.version_changed(manifest("0.1.0"), "{}") is None


def test_new_manifest_with_non_string_version_returns_none():
    assert version_changed.version_changed(None, '{"version": 2}') is None


@pytest.fixture
def repo(tmp_path, monkeypatch):
    env = {
        # Ignore the user's and the system git config (signing, hooks, templates).
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TEMPLATE_DIR": "",
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.chdir(tmp_path)

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], check=True, capture_output=True, text=True
        ).stdout.strip()

    git("init", "-q")

    def commit(version: str | None) -> str:
        path = tmp_path / MANIFEST
        path.parent.mkdir(parents=True, exist_ok=True)
        if version is None:
            path.unlink(missing_ok=True)
            (tmp_path / "other.txt").write_text(str(os.urandom(4)))
        else:
            path.write_text(manifest(version))
        git("add", "-A")
        git("commit", "-q", "--allow-empty", "-m", "c")
        return git("rev-parse", "HEAD")

    return commit


def test_main_prints_the_bumped_version(repo, capsys):
    before = repo("0.1.0")
    after = repo("0.2.0")
    assert version_changed.main([before, after]) == 0
    assert capsys.readouterr().out == "0.2.0\n"


def test_main_prints_nothing_when_unchanged(repo, capsys):
    before = repo("0.1.0")
    after = repo("0.1.0")  # rewrites the same file; only a new commit
    assert version_changed.main([before, after]) == 0
    assert capsys.readouterr().out == ""


def test_main_treats_the_all_zero_sha_as_a_new_file(repo, capsys):
    after = repo("0.1.0")
    assert version_changed.main([ZERO, after]) == 0
    assert capsys.readouterr().out == "0.1.0\n"


def test_main_treats_an_empty_before_as_a_new_file(repo, capsys):
    after = repo("0.1.0")
    assert version_changed.main(["", after]) == 0
    assert capsys.readouterr().out == "0.1.0\n"


def test_main_treats_a_commit_without_the_file_as_a_new_file(repo, capsys):
    before = repo(None)
    after = repo("0.1.0")
    assert version_changed.main([before, after]) == 0
    assert capsys.readouterr().out == "0.1.0\n"


def test_main_fails_when_the_new_manifest_cannot_be_read(repo, capsys):
    before = repo("0.1.0")
    after = repo(None)
    assert version_changed.main([before, after]) == 1
    assert "manifest" in capsys.readouterr().err


def test_script_entry_point(repo, monkeypatch, capsys):
    before = repo("0.1.0")
    after = repo("0.3.0")
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), before, after])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert exit_info.value.code == 0
    assert capsys.readouterr().out == "0.3.0\n"
