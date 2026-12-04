import runpy
import sys
from pathlib import Path

import changelog_section
import pytest

ROOT = Path(__file__).parents[2]
SCRIPT = ROOT / "scripts" / "changelog_section.py"

CHANGELOG = """# Changelog

## [Unreleased]

### Added

- Pending.

## [0.2.0] - 2026-12-10

### Fixed

- Second fix.

## [0.1.0] - 2026-12-02

### Added

- First thing.

[0.1.0]: https://example.invalid/0.1.0
"""


def test_extracts_a_middle_section():
    assert changelog_section.extract_section(CHANGELOG, "0.2.0") == (
        "### Fixed\n\n- Second fix."
    )


def test_last_section_stops_before_the_link_references():
    assert changelog_section.extract_section(CHANGELOG, "0.1.0") == (
        "### Added\n\n- First thing."
    )


def test_last_section_without_link_references_runs_to_the_end():
    text = "## [0.1.0] - x\n\n- Only thing.\n"
    assert changelog_section.extract_section(text, "0.1.0") == "- Only thing."


def test_bracketed_text_inside_a_section_is_not_a_link_reference():
    text = "## [0.1.0] - x\n\n- See [the docs] for more.\n- [x] done\n"
    assert changelog_section.extract_section(text, "0.1.0") == (
        "- See [the docs] for more.\n- [x] done"
    )


def test_missing_version_returns_none():
    assert changelog_section.extract_section(CHANGELOG, "9.9.9") is None


def test_version_is_matched_exactly():
    assert changelog_section.extract_section(CHANGELOG, "0.2") is None


def test_empty_section_returns_none():
    assert (
        changelog_section.extract_section("## [0.3.0] - x\n\n## [0.2.0]\n", "0.3.0")
        is None
    )


def test_main_prints_the_section(tmp_path, capsys):
    path = tmp_path / "CHANGELOG.md"
    path.write_text(CHANGELOG)
    assert changelog_section.main(["0.2.0", "--file", str(path)]) == 0
    assert capsys.readouterr().out == "### Fixed\n\n- Second fix.\n"


def test_main_fails_for_a_missing_section(tmp_path, capsys):
    path = tmp_path / "CHANGELOG.md"
    path.write_text(CHANGELOG)
    assert changelog_section.main(["9.9.9", "--file", str(path)]) == 1
    assert "9.9.9" in capsys.readouterr().err


def test_main_defaults_to_the_repository_changelog(capsys):
    # No release will ever have version 9.9.9, so the repository changelog has no
    # such section whatever it contains (this test must survive the first release).
    assert changelog_section.main(["9.9.9"]) == 1


def test_script_entry_point(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "9.9.9"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert exit_info.value.code == 1
    assert "9.9.9" in capsys.readouterr().err


def test_section_keeps_several_changed_entries_and_any_standard_heading():
    text = (
        "## [0.2.0] - 2026-12-10\n\n### Changed\n\n- One.\n- Two.\n\n"
        "### Security\n\n- Fix.\n\n## [0.1.0] - 2026-12-02\n\n- Old.\n"
    )
    assert changelog_section.extract_section(text, "0.2.0") == (
        "### Changed\n\n- One.\n- Two.\n\n### Security\n\n- Fix."
    )
