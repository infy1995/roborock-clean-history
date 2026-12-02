"""Print the CHANGELOG.md section of one released version (the release notes).

Usage: python scripts/changelog_section.py 0.1.0 [--file CHANGELOG.md]

Exit code 1 (with a message on stderr) when the version has no section or the
section is empty.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parents[1] / "CHANGELOG.md"


def extract_section(text: str, version: str) -> str | None:
    """Return the body under `## [version]`, or None when missing or empty."""
    heading = re.compile(rf"^## \[{re.escape(version)}\].*$", re.MULTILINE)
    start = heading.search(text)
    if start is None:
        return None
    rest = text[start.end() :]
    # The section ends at the next release heading or, for the last section, at
    # the Keep a Changelog link references (`[0.1.0]: https://...`) at the bottom.
    end = re.search(r"^(?:## \[|\[[^\]]+\]: )", rest, re.MULTILINE)
    body = rest[: end.start()] if end else rest
    return body.strip() or None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", help="version without the leading v, e.g. 0.1.0")
    parser.add_argument("--file", type=Path, default=CHANGELOG)
    args = parser.parse_args(argv)

    section = extract_section(args.file.read_text(encoding="utf-8"), args.version)
    if section is None:
        print(f"No changelog section for {args.version}", file=sys.stderr)
        return 1
    print(section)
    return 0


if __name__ == "__main__":
    sys.exit(main())
