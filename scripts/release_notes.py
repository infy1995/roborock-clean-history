"""Compose the release body: curated notes, then a collapsed pull request list.

Usage: python3 release_notes.py CURATED.md GENERATED.md > body.md

CURATED.md is the CHANGELOG section of the release. GENERATED.md is the body
GitHub generates ("## What's Changed", the pull requests, optional
"## New Contributors" and a "**Full Changelog**" line). The pull request list
goes into a collapsed <details> block; the Full Changelog line stays below it.

Standard library only: the release job runs this file with the runner's
system Python and no installed packages.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SUMMARY = "What's Changed"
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


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print(__doc__.splitlines()[2], file=sys.stderr)
        return 2
    curated, generated = (Path(name).read_text(encoding="utf-8") for name in args)
    sys.stdout.write(compose(curated, generated))
    return 0


if __name__ == "__main__":
    sys.exit(main())
