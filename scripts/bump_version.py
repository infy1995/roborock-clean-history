"""Bump the project version in one step.

Usage: python scripts/bump_version.py X.Y.Z

- Writes X.Y.Z to `version` in the integration's manifest.json, the single
  source of truth (the card build reads it from there).
- Rolls CHANGELOG.md: the content of `## [Unreleased]` moves under a new
  `## [X.Y.Z] - <today>` heading and a fresh, empty `## [Unreleased]` stays on
  top.
- Prints the suggested commit message `chore(release): X.Y.Z`.

X.Y.Z must be a plain version, strictly greater than the current one, and
`## [Unreleased]` must have entries. On any problem nothing is changed and the
exit code is 1 with a message on stderr.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path("custom_components") / "roborock_dashboard" / "manifest.json"
CHANGELOG = Path("CHANGELOG.md")

VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
VERSION_LINE = re.compile(r'^(\s*"version"\s*:\s*")[^"]*(")', re.MULTILINE)
UNRELEASED = re.compile(r"^## \[Unreleased\][^\n]*\n", re.MULTILINE)
# A section ends at the next release heading or at the Keep a Changelog link
# references (`[0.1.0]: https://...`) at the bottom of the file.
SECTION_END = re.compile(r"^(?:## \[|\[[^\]]+\]: )", re.MULTILINE)


class BumpError(Exception):
    """A problem that stops the bump; the message is shown to the user."""


def parse_version(text: str) -> tuple[int, int, int]:
    """Parse a plain `X.Y.Z` version into a comparable tuple."""
    match = VERSION.fullmatch(text) if isinstance(text, str) else None
    if match is None:
        raise BumpError(f"{text!r} is not a plain version of the form X.Y.Z")
    major, minor, patch = match.groups()
    return int(major), int(minor), int(patch)


def set_manifest_version(text: str, version: str) -> str:
    """Return the manifest text with only the `version` value replaced."""
    result = VERSION_LINE.sub(lambda m: f"{m[1]}{version}{m[2]}", text, count=1)
    # `version` is a validated X.Y.Z, so the substitution cannot break the JSON.
    if json.loads(result)["version"] != version:
        raise BumpError('could not rewrite the "version" line of manifest.json')
    return result


def roll_changelog(text: str, version: str, today: date) -> str:
    """Move the Unreleased entries under a new heading for `version`."""
    heading = UNRELEASED.search(text)
    if heading is None:
        raise BumpError("CHANGELOG.md has no [Unreleased] section")
    rest = text[heading.end() :]
    end = SECTION_END.search(rest)
    body = rest[: end.start()] if end else rest
    tail = rest[end.start() :] if end else ""
    entries = [
        line
        for line in body.splitlines()
        if line.strip() and not line.startswith("### ")
    ]
    if not entries:
        raise BumpError("[Unreleased] has no entries, so there is nothing to release")
    released = f"## [{version}] - {today.isoformat()}\n\n{body.strip()}\n"
    rolled = f"{text[: heading.start()]}## [Unreleased]\n\n{released}"
    return f"{rolled}\n{tail}" if tail else rolled


def read(path: Path) -> str:
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            return handle.read()
    except OSError as error:
        raise BumpError(f"cannot read {path.name}: {error.strerror}") from error


def current_version(manifest_text: str) -> str:
    try:
        # parse_version rejects anything that is not a string.
        version: str = json.loads(manifest_text)["version"]
        parse_version(version)
    except (ValueError, KeyError, TypeError, BumpError) as error:
        raise BumpError("manifest.json has no readable X.Y.Z version") from error
    return version


def bump(version: str, root: Path, today: date) -> str:
    """Apply the bump under root and return the previous version."""
    new = parse_version(version)
    manifest_text = read(root / MANIFEST)
    changelog_text = read(root / CHANGELOG)
    old = current_version(manifest_text)
    if new <= parse_version(old):
        raise BumpError(f"{version} must be greater than the current version {old}")
    manifest_new = set_manifest_version(manifest_text, version)
    # CHANGELOG.md may have CRLF line endings (a Windows checkout); keep them.
    eol = "\r\n" if "\r\n" in changelog_text else "\n"
    changelog_new = roll_changelog(
        changelog_text.replace("\r\n", "\n"), version, today
    ).replace("\n", eol)
    # Both results exist before anything is written, so a refusal changes nothing.
    (root / MANIFEST).write_text(manifest_new, encoding="utf-8", newline="")
    (root / CHANGELOG).write_text(changelog_new, encoding="utf-8", newline="")
    return old


def main(
    argv: list[str] | None = None,
    root: Path = ROOT,
    today: date | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", help="the new version, plain X.Y.Z")
    args = parser.parse_args(argv)

    try:
        old = bump(args.version, root, today or date.today())
    except BumpError as error:
        print(f"Bump failed: {error}", file=sys.stderr)
        return 1
    print(f"Bumped {old} -> {args.version} (manifest.json, CHANGELOG.md).")
    print("Review the changes, then commit with the message:")
    print(f"chore(release): {args.version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
