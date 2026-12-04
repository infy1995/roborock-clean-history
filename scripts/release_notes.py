"""Compose the release body: curated notes, then a collapsed pull request list.

Usage:
  python3 release_notes.py compose CURATED.md GENERATED.md > body.md
  gh release list --limit 2 --json tagName | python3 release_notes.py previous vX.Y.Z

CURATED.md is the CHANGELOG section of the release. GENERATED.md is the body
GitHub generates ("## What's Changed", the pull requests, optional
"## New Contributors" and a "**Full Changelog**" line). The pull request list
goes into a collapsed <details> block; the Full Changelog line stays below it.

`previous` reads the JSON of `gh release list` on stdin and prints the newest
release tag that is not the one being released (nothing when there is none),
so a retried release never uses itself as the base of its generated notes.

Standard library only: the release job runs this file with the runner's
system Python and no installed packages.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SUMMARY = "What's Changed"
USAGE = "Usage: release_notes.py compose CURATED.md GENERATED.md | previous VERSION_TAG"
_HEADING = re.compile(r"^## What's Changed[ \t]*$", re.MULTILINE)
_FULL_CHANGELOG = re.compile(r"^\*\*Full Changelog\*\*:.*$", re.MULTILINE)


def compose(curated: str, generated: str) -> str:
    """Return the release body; the curated text is kept as it is."""
    generated = generated.replace("\r\n", "\n")
    full_changelog = _FULL_CHANGELOG.search(generated)
    footer = full_changelog.group(0).strip() if full_changelog else ""
    inner = _FULL_CHANGELOG.sub("", generated)
    inner = _HEADING.sub("", inner, count=1).strip()

    parts = [curated.rstrip("\n")]
    if inner:
        parts.append(
            f"<details>\n<summary>{SUMMARY}</summary>\n\n{inner}\n\n</details>"
        )
    if footer:
        parts.append(footer)
    return "\n\n".join(parts) + "\n"


def previous_tag(releases_json: str, current: str) -> str:
    """Return the newest release tag other than `current` ('' when none)."""
    releases = json.loads(releases_json)
    return next((r["tagName"] for r in releases if r["tagName"] != current), "")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    match args:
        case ["compose", curated_file, generated_file]:
            curated, generated = (
                Path(name).read_text(encoding="utf-8")
                for name in (curated_file, generated_file)
            )
            sys.stdout.write(compose(curated, generated))
        case ["previous", current]:
            print(previous_tag(sys.stdin.read(), current))
        case _:
            print(USAGE, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
