"""Print the new manifest version when a push bumped it (release decision).

Usage: python scripts/version_changed.py BEFORE_SHA AFTER_SHA

Reads `version` of the integration's manifest.json at both commits with
`git show`. Prints the version of AFTER_SHA when it differs from BEFORE_SHA or
the manifest did not exist (or was unreadable) at BEFORE_SHA, and prints
nothing when it is unchanged. An empty or all-zero BEFORE_SHA (the first push
of a branch) counts as a missing manifest.

Exit code 1 (with a message on stderr) when the manifest at AFTER_SHA cannot be
read or has no usable version.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys

MANIFEST = "custom_components/roborock_dashboard/manifest.json"


def manifest_version(text: str | None) -> str | None:
    """Return the `version` string of manifest JSON text, None when unusable."""
    if text is None:
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    version = data.get("version") if isinstance(data, dict) else None
    return version if isinstance(version, str) else None


def version_changed(before_json: str | None, after_json: str) -> str | None:
    """Return the new version when it changed or was introduced, else None."""
    after = manifest_version(after_json)
    if after is None or after == manifest_version(before_json):
        return None
    return after


def git_show(sha: str) -> str | None:
    """Return the manifest at a commit, None when the commit or file is missing."""
    if not sha.strip("0"):
        return None
    result = subprocess.run(
        ["git", "show", f"{sha}:{MANIFEST}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return result.stdout if result.returncode == 0 else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("before", help="commit before the push (may be all zeros)")
    parser.add_argument("after", help="commit after the push")
    args = parser.parse_args(argv)

    after_json = git_show(args.after)
    if after_json is None or manifest_version(after_json) is None:
        print(f"No usable manifest version at {args.after}", file=sys.stderr)
        return 1
    version = version_changed(git_show(args.before), after_json)
    if version is not None:
        print(version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
