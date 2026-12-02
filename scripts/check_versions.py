"""Check that the release versions of the project agree.

Sources: `version` in the integration's manifest.json, `version` in
card/package.json, and the newest released heading (`## [X.Y.Z]`) in
CHANGELOG.md. `## [Unreleased]` is skipped.

Rules:
- manifest and card must always be equal.
- While the changelog has no released section yet, it is not compared and is
  left out of the result. Once one exists, it must equal the other two.
- With `--tag vX.Y.Z` a released changelog section must exist, and every
  version must equal the tag without its leading `v`.

Exit code 0 when consistent, 1 (with a message on stderr) otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path("custom_components") / "roborock_clean_history" / "manifest.json"
RELEASED_HEADING = re.compile(r"^## \[(\d+\.\d+\.\d+)\]", re.MULTILINE)


def collect_versions(root: Path) -> dict[str, str]:
    """Return the versions found under root, keyed manifest, card, changelog."""
    versions = {
        "manifest": json.loads((root / MANIFEST).read_text(encoding="utf-8"))[
            "version"
        ],
        "card": json.loads(
            (root / "card" / "package.json").read_text(encoding="utf-8")
        )["version"],
    }
    released = RELEASED_HEADING.search(
        (root / "CHANGELOG.md").read_text(encoding="utf-8")
    )
    if released:
        versions["changelog"] = released.group(1)
    return versions


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tag", help="release tag (vX.Y.Z) the versions must equal")
    args = parser.parse_args(argv)

    versions = collect_versions(root)
    problems = []
    if args.tag is not None:
        if "changelog" not in versions:
            problems.append("CHANGELOG.md has no released section for this tag")
        expected = args.tag
        if any(f"v{version}" != expected for version in versions.values()):
            problems.append(f"versions do not all equal the tag {expected}")
    elif len(set(versions.values())) > 1:
        problems.append("versions differ")

    if problems:
        found = ", ".join(f"{name}={version}" for name, version in versions.items())
        print(f"Version check failed ({'; '.join(problems)}): {found}", file=sys.stderr)
        return 1
    print(f"Versions consistent: {', '.join(sorted(set(versions.values())))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
