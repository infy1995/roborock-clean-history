"""Enforce the fixtures policy described in tests/fixtures/README.md."""

from pathlib import Path

from tests.fixtures_policy import MAX_BYTES, find_violations

FIXTURES = Path(__file__).parents[1] / "fixtures"


def test_fixtures_are_small_and_text_only() -> None:
    assert find_violations(FIXTURES) == []


def test_fixtures_policy_catches_binary(tmp_path: Path) -> None:
    (tmp_path / "map.bin").write_bytes(b"\x00\x01")
    violations = find_violations(tmp_path)
    assert len(violations) == 1
    assert "map.bin" in violations[0]
    assert "extension" in violations[0]


def test_fixtures_policy_catches_oversized_file(tmp_path: Path) -> None:
    (tmp_path / "big.json").write_text("x" * MAX_BYTES)
    violations = find_violations(tmp_path)
    assert len(violations) == 1
    assert "big.json" in violations[0]
    assert "too large" in violations[0]


def test_fixtures_policy_accepts_allowed_files_below_limit(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("policy")
    (tmp_path / "a.json").write_text("{}")
    (tmp_path / "b.yaml").write_text("a: 1")
    (tmp_path / "c.txt").write_text("x" * (MAX_BYTES - 1))
    assert find_violations(tmp_path) == []


def test_fixtures_policy_checks_nested_files_and_ignores_directories(
    tmp_path: Path,
) -> None:
    nested = tmp_path / "vacuum" / "history"
    nested.mkdir(parents=True)
    (nested / "run.PNG").write_bytes(b"")
    violations = find_violations(tmp_path)
    assert len(violations) == 1
    assert "run.PNG" in violations[0]


def test_fixtures_policy_allows_readme_only_at_top_level(tmp_path: Path) -> None:
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "README.md").write_text("not the policy file")
    assert len(find_violations(tmp_path)) == 1


def test_fixtures_policy_reports_both_problems_for_one_file(tmp_path: Path) -> None:
    (tmp_path / "huge.bin").write_bytes(b"0" * MAX_BYTES)
    assert len(find_violations(tmp_path)) == 2


def test_missing_fixtures_directory_has_no_violations(tmp_path: Path) -> None:
    assert find_violations(tmp_path / "absent") == []
