import importlib.util
from pathlib import Path

ROOT = Path(__file__).parents[1]
_spec = importlib.util.spec_from_file_location(
    "changelog_section", ROOT / "scripts" / "changelog_section.py"
)
changelog_section = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(changelog_section)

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


def test_extracts_the_last_section_up_to_the_end():
    assert changelog_section.extract_section(CHANGELOG, "0.1.0") == (
        "### Added\n\n- First thing.\n\n[0.1.0]: https://example.invalid/0.1.0"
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
    # The repository changelog has no released section yet.
    assert changelog_section.main(["9.9.9"]) == 1
