"""Checks for the user documentation in docs/ and the links to it."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
DOCS = ROOT / "docs"
BLOB = "https://github.com/infy1995/roborock-dashboard/blob/main/"
LINK = re.compile(r"\]\(([^)\s]+)\)")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _pages() -> list[Path]:
    pages = sorted(DOCS.glob("*.md"))
    assert pages, "no documentation pages found"
    return pages


def _anchors(path: Path) -> set[str]:
    """Return the anchors GitHub makes from the headings of a page."""
    text = re.sub(r"^```.*?^```", "", _read(path), flags=re.M | re.S)
    return {
        re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-")
        for title in re.findall(r"^#+ (.+)$", text, flags=re.M)
    }


def _check_target(source: Path, target: Path, anchor: str) -> None:
    assert target.is_file(), f"{source.name}: no file {target}"
    if anchor:
        assert anchor in _anchors(target), f"{source.name}: no #{anchor} in {target}"


def test_every_page_is_linked_from_readme_and_index() -> None:
    """A page nobody can reach from the README or the index is lost."""
    readme = set(LINK.findall(_read(ROOT / "README.md")))
    index = set(LINK.findall(_read(DOCS / "README.md")))
    for page in _pages():
        assert f"{BLOB}docs/{page.name}" in readme, page.name
        if page.name != "README.md":
            assert page.name in index, page.name


def test_readme_links_are_absolute_and_exist() -> None:
    """The Marketplace shows the README, so its links must work from anywhere."""
    source = ROOT / "README.md"
    for link in LINK.findall(_read(source)):
        assert link.startswith("https://"), link
        if link.startswith(BLOB):
            path, _, anchor = link.removeprefix(BLOB).partition("#")
            _check_target(source, ROOT / path, anchor)


def test_relative_links_in_docs_exist() -> None:
    """Links between the pages point at existing files and headings."""
    for page in _pages():
        for link in LINK.findall(_read(page)):
            if "://" in link:
                continue
            path, _, anchor = link.partition("#")
            target = (page.parent / path).resolve() if path else page
            _check_target(page, target, anchor)


def test_readme_stays_short() -> None:
    """Details (tables, automations) belong in docs/, not in the README."""
    readme = _read(ROOT / "README.md")
    assert not re.search(r"^\s*\|", readme, flags=re.M), "table in README"
    assert "automation:" not in readme
    assert len(readme.splitlines()) <= 120
