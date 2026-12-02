"""Guard against leftovers of the old project name (Roborock Clean History)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent.parent

OLD_NAMES = (
    "roborock_clean_history",
    "roborock-clean-history",
    "Roborock Clean History",
    "RoborockCleanHistory",
    "CleanHistoryManager",
    "CleanHistoryConfigEntry",
    "CleanHistoryConfigFlow",
    "CleanHistoryOptionsFlow",
)
NEW_DOMAIN = "roborock_dashboard"
NEW_ZIP = f"{NEW_DOMAIN}.zip"
UPGRADE_HEADING = "## Upgrading from Roborock Clean History"

# The changelog keeps the released history; this file lists the old names.
ALLOWED_FILES = {"CHANGELOG.md", "tests/test_rename_guard.py"}
# Fallback tree walk (only used when git cannot list files): skipped folders.
SKIPPED_DIRS = {
    ".git",
    ".superpowers",
    ".claude",
    ".venv",
    "node_modules",
    "dist",
    "coverage",
    "frontend",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
}


def _tracked_files() -> list[str]:
    """Return tracked files via `git ls-files`, or a documented tree walk.

    The walk is used when git is missing or does not see the checkout (for
    example a worktree whose `.git` pointer is not valid on this platform).
    It skips untracked build output and tooling folders.
    """
    git = shutil.which("git")
    if git is not None:
        result = subprocess.run(  # noqa: S603
            [git, "ls-files", "-z"],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        if result.returncode == 0 and result.stdout:
            return [p for p in result.stdout.decode().split("\0") if p]
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in ROOT.rglob("*")
        if path.is_file() and not SKIPPED_DIRS & set(path.relative_to(ROOT).parts)
    )


def _read_text(relative: str) -> str | None:
    """Return the file as text, or None for binary or missing files."""
    try:
        return (ROOT / relative).read_text(encoding="utf-8")
    except (UnicodeDecodeError, FileNotFoundError):
        return None


def _upgrade_section(readme: str) -> str:
    """Return the README upgrade section: from its heading to the next `## `."""
    start = readme.index(UPGRADE_HEADING)
    following = re.search(r"^## ", readme[start + len(UPGRADE_HEADING) :], re.M)
    if following is None:
        return readme[start:]
    return readme[start : start + len(UPGRADE_HEADING) + following.start()]


def test_no_old_project_name_remains() -> None:
    """Only the changelog, the upgrade section and this guard name the old project."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert UPGRADE_HEADING in readme.splitlines()
    section = _upgrade_section(readme)

    offenders: list[str] = []
    for relative in _tracked_files():
        if relative in ALLOWED_FILES:
            continue
        text = _read_text(relative)
        if text is None:
            continue
        if relative == "README.md":
            text = text.replace(section, "")
        offenders.extend(
            f"{relative}: {old}" for old in OLD_NAMES if old in text or old in relative
        )
    assert not offenders, "\n".join(offenders)


def test_integration_folder_is_named_after_the_domain() -> None:
    """The package folder equals the manifest domain; the old folder is gone."""
    folder = ROOT / "custom_components" / NEW_DOMAIN
    assert folder.is_dir()
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["domain"] == NEW_DOMAIN
    assert not (ROOT / "custom_components" / "roborock_clean_history").exists()


def test_release_names_agree() -> None:
    """The zip and bundle names match in hacs.json, the workflow and the build."""
    hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert hacs["filename"] == NEW_ZIP

    workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8"
    )
    assert NEW_ZIP in workflow
    assert set(re.findall(r"[\w.-]+\.zip", workflow)) == {NEW_ZIP}

    card = (ROOT / "custom_components" / NEW_DOMAIN / "card.py").read_text(
        encoding="utf-8"
    )
    bundle = re.search(r'"frontend" / "([^"]+\.js)"', card)
    assert bundle is not None
    vite = (ROOT / "card" / "vite.config.ts").read_text(encoding="utf-8")
    built = re.search(r"fileName: \(\) => '([^']+)'", vite)
    assert built is not None
    common = (ROOT / "scripts" / "card_common.sh").read_text(encoding="utf-8")
    rel = re.search(r'^BUNDLE_REL="([^"]+)"', common, re.M)
    assert rel is not None
    assert bundle.group(1) == built.group(1) == Path(rel.group(1)).name

    out_dir = re.search(r"outDir: '([^']+)'", vite)
    assert out_dir is not None
    package_dir = Path("custom_components") / NEW_DOMAIN
    assert (
        (ROOT / "card" / out_dir.group(1)).resolve()
        == (ROOT / package_dir / "frontend").resolve()
        == (ROOT / Path(rel.group(1)).parent).resolve()
    )
