import json
import runpy
import sys
from datetime import date
from pathlib import Path

import bump_version
import pytest

ROOT = Path(__file__).parents[2]
SCRIPT = ROOT / "scripts" / "bump_version.py"
MANIFEST = Path("custom_components") / "roborock_dashboard" / "manifest.json"
TODAY = date(2026, 12, 10)

MANIFEST_TEXT = """{
  "domain": "roborock_dashboard",
  "name": "Roborock Dashboard",
  "dependencies": ["roborock", "http"],
  "version": "0.1.0"
}
"""
CHANGELOG_TEXT = """# Changelog

Intro text.

## [Unreleased]

### Added

- Thing one.
- Thing two.

### Fixed

- A bug.

## [0.1.0] - 2026-12-02

### Added

- First release.
"""


def make_tree(
    root: Path, manifest: str | None = MANIFEST_TEXT, changelog: str | None = None
) -> Path:
    if manifest is not None:
        (root / MANIFEST).parent.mkdir(parents=True)
        (root / MANIFEST).write_text(manifest, encoding="utf-8")
    if changelog is not None:
        (root / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    return root


@pytest.mark.parametrize(
    ("text", "expected"),
    [("0.0.0", (0, 0, 0)), ("0.2.0", (0, 2, 0)), ("10.20.30", (10, 20, 30))],
)
def test_parse_version_accepts_plain_versions(text, expected):
    assert bump_version.parse_version(text) == expected


@pytest.mark.parametrize(
    "text",
    ["", "1", "1.2", "1.2.3.4", "v1.2.3", "1.2.3-rc.1", "1.2.x", " 1.2.3", "01.2.3"],
)
def test_parse_version_rejects_everything_else(text):
    with pytest.raises(bump_version.BumpError, match=r"X\.Y\.Z"):
        bump_version.parse_version(text)


def test_parse_version_rejects_non_strings():
    with pytest.raises(bump_version.BumpError):
        bump_version.parse_version(None)  # type: ignore[arg-type]


def test_set_manifest_version_changes_only_the_version_value():
    result = bump_version.set_manifest_version(MANIFEST_TEXT, "0.2.0")
    assert result == MANIFEST_TEXT.replace('"0.1.0"', '"0.2.0"')
    assert result.endswith("}\n")
    assert list(json.loads(result)) == list(json.loads(MANIFEST_TEXT))


def test_set_manifest_version_without_trailing_newline_keeps_it_that_way():
    text = MANIFEST_TEXT.rstrip("\n")
    assert bump_version.set_manifest_version(text, "0.2.0").endswith("}")


def test_set_manifest_version_fails_when_the_line_cannot_be_rewritten():
    with pytest.raises(bump_version.BumpError, match="rewrite"):
        bump_version.set_manifest_version('{"version": "0.1.0"}', "0.2.0")


def test_roll_moves_unreleased_content_under_the_new_heading():
    result = bump_version.roll_changelog(CHANGELOG_TEXT, "0.2.0", TODAY)
    assert (
        result
        == """# Changelog

Intro text.

## [Unreleased]

## [0.2.0] - 2026-12-10

### Added

- Thing one.
- Thing two.

### Fixed

- A bug.

## [0.1.0] - 2026-12-02

### Added

- First release.
"""
    )


def test_roll_leaves_a_fresh_unreleased_without_empty_subsections():
    result = bump_version.roll_changelog(CHANGELOG_TEXT, "0.2.0", TODAY)
    head = result.split("## [0.2.0]")[0]
    assert head.endswith("## [Unreleased]\n\n")
    assert "###" not in head


def test_roll_works_on_the_last_section_of_the_file():
    text = "# Changelog\n\n## [Unreleased]\n\n- Only entry.\n"
    assert bump_version.roll_changelog(text, "0.1.0", TODAY) == (
        "# Changelog\n\n## [Unreleased]\n\n## [0.1.0] - 2026-12-10\n\n- Only entry.\n"
    )


def test_roll_keeps_trailing_link_references():
    text = (
        "## [Unreleased]\n\n- New.\n\n## [0.1.0] - 2026-12-02\n\n- Old.\n\n"
        "[Unreleased]: https://example.invalid/compare/v0.1.0...HEAD\n"
    )
    result = bump_version.roll_changelog(text, "0.2.0", TODAY)
    assert result.endswith(
        "- Old.\n\n[Unreleased]: https://example.invalid/compare/v0.1.0...HEAD\n"
    )
    assert "## [0.2.0] - 2026-12-10\n\n- New.\n\n## [0.1.0]" in result


def test_roll_keeps_link_references_directly_after_unreleased():
    text = "## [Unreleased]\n\n- New.\n\n[Unreleased]: https://example.invalid/x\n"
    result = bump_version.roll_changelog(text, "0.1.0", TODAY)
    assert result == (
        "## [Unreleased]\n\n## [0.1.0] - 2026-12-10\n\n- New.\n\n"
        "[Unreleased]: https://example.invalid/x\n"
    )


def test_roll_fails_without_an_unreleased_section():
    with pytest.raises(bump_version.BumpError, match=r"no \[Unreleased\]"):
        bump_version.roll_changelog("# Changelog\n\n## [0.1.0] - x\n", "0.2.0", TODAY)


@pytest.mark.parametrize(
    "text",
    [
        "## [Unreleased]\n",
        "## [Unreleased]\n\n\n## [0.1.0] - 2026-12-02\n\n- Old.\n",
        "## [Unreleased]\n\n### Added\n\n### Fixed\n\n## [0.1.0] - x\n",
    ],
)
def test_roll_fails_when_unreleased_has_no_entries(text):
    with pytest.raises(bump_version.BumpError, match="nothing to release"):
        bump_version.roll_changelog(text, "0.2.0", TODAY)


def test_main_bumps_manifest_and_changelog(tmp_path, capsys):
    make_tree(tmp_path, changelog=CHANGELOG_TEXT)
    assert bump_version.main(["0.2.0"], root=tmp_path, today=TODAY) == 0

    manifest = (tmp_path / MANIFEST).read_text(encoding="utf-8")
    assert manifest == MANIFEST_TEXT.replace('"0.1.0"', '"0.2.0"')
    changelog = (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [Unreleased]\n\n## [0.2.0] - 2026-12-10\n\n### Added" in changelog
    out = capsys.readouterr().out
    assert "0.1.0 -> 0.2.0" in out
    assert "chore(release): 0.2.0" in out


def test_main_defaults_the_date_to_today(tmp_path):
    make_tree(tmp_path, changelog=CHANGELOG_TEXT)
    assert bump_version.main(["0.2.0"], root=tmp_path) == 0
    changelog = (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## [0.2.0] - {date.today().isoformat()}" in changelog


@pytest.mark.parametrize("new", ["0.1.0", "0.0.9", "0.0.99"])
def test_main_rejects_a_version_that_is_not_greater(new, tmp_path, capsys):
    make_tree(tmp_path, changelog=CHANGELOG_TEXT)
    assert bump_version.main([new], root=tmp_path, today=TODAY) == 1
    assert "greater than" in capsys.readouterr().err
    assert (tmp_path / MANIFEST).read_text(encoding="utf-8") == MANIFEST_TEXT
    assert (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8") == CHANGELOG_TEXT


def test_main_compares_numerically_not_as_text(tmp_path):
    make_tree(
        tmp_path,
        MANIFEST_TEXT.replace("0.1.0", "0.9.0"),
        CHANGELOG_TEXT,
    )
    assert bump_version.main(["0.10.0"], root=tmp_path, today=TODAY) == 0


def test_main_rejects_an_invalid_version(tmp_path, capsys):
    make_tree(tmp_path, changelog=CHANGELOG_TEXT)
    assert bump_version.main(["v0.2.0"], root=tmp_path, today=TODAY) == 1
    assert "X.Y.Z" in capsys.readouterr().err


def test_main_reports_a_missing_manifest(tmp_path, capsys):
    make_tree(tmp_path, manifest=None, changelog=CHANGELOG_TEXT)
    assert bump_version.main(["0.2.0"], root=tmp_path, today=TODAY) == 1
    assert "manifest.json" in capsys.readouterr().err


def test_main_reports_a_missing_changelog(tmp_path, capsys):
    make_tree(tmp_path)
    assert bump_version.main(["0.2.0"], root=tmp_path, today=TODAY) == 1
    assert "CHANGELOG.md" in capsys.readouterr().err
    assert (tmp_path / MANIFEST).read_text(encoding="utf-8") == MANIFEST_TEXT


@pytest.mark.parametrize("manifest", ["{not json", "{}", '{"version": 1}', "[1]"])
def test_main_reports_an_unreadable_manifest_version(manifest, tmp_path, capsys):
    make_tree(tmp_path, manifest, CHANGELOG_TEXT)
    assert bump_version.main(["0.2.0"], root=tmp_path, today=TODAY) == 1
    assert "manifest" in capsys.readouterr().err


def test_main_refuses_without_unreleased_content_and_changes_nothing(tmp_path, capsys):
    empty = "# Changelog\n\n## [Unreleased]\n\n## [0.1.0] - 2026-12-02\n\n- Old.\n"
    make_tree(tmp_path, changelog=empty)
    assert bump_version.main(["0.2.0"], root=tmp_path, today=TODAY) == 1
    assert "nothing to release" in capsys.readouterr().err
    assert (tmp_path / MANIFEST).read_text(encoding="utf-8") == MANIFEST_TEXT
    assert (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8") == empty


def test_main_reports_a_manifest_it_cannot_rewrite(tmp_path, capsys):
    make_tree(tmp_path, '{"version": "0.1.0"}', CHANGELOG_TEXT)
    assert bump_version.main(["0.2.0"], root=tmp_path, today=TODAY) == 1
    assert "rewrite" in capsys.readouterr().err
    assert (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8") == CHANGELOG_TEXT


def test_main_requires_a_version_argument():
    with pytest.raises(SystemExit):
        bump_version.main([], root=ROOT)


def test_script_entry_point(monkeypatch, capsys):
    # An invalid version is refused before any file is read, so running the real
    # script cannot touch the repository.
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "not-a-version"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert exit_info.value.code == 1
    assert "X.Y.Z" in capsys.readouterr().err


def test_main_keeps_crlf_line_endings_of_the_changelog(tmp_path):
    crlf = CHANGELOG_TEXT.replace("\n", "\r\n")
    make_tree(tmp_path)
    (tmp_path / "CHANGELOG.md").write_bytes(crlf.encode())
    assert bump_version.main(["0.2.0"], root=tmp_path, today=TODAY) == 0
    raw = (tmp_path / "CHANGELOG.md").read_bytes().decode()
    assert raw.count("\r\n") == raw.count("\n")
    assert raw == bump_version.roll_changelog(CHANGELOG_TEXT, "0.2.0", TODAY).replace(
        "\n", "\r\n"
    )


def test_roll_keeps_several_changed_entries_and_any_standard_heading():
    text = (
        "## [Unreleased]\n\n### Changed\n\n- One.\n- Two.\n- Three.\n\n"
        "### Security\n\n- Fix.\n\n### Deprecated\n\n- Old.\n\n"
        "## [0.1.0] - 2026-12-02\n\n- Old.\n"
    )
    result = bump_version.roll_changelog(text, "0.2.0", TODAY)
    assert result.startswith(
        "## [Unreleased]\n\n## [0.2.0] - 2026-12-10\n\n### Changed"
    )
    assert (
        "- One.\n- Two.\n- Three.\n\n### Security\n\n- Fix.\n\n### Deprecated" in result
    )
