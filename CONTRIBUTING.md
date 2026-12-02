# Contributing

## Development flow

Everything is tested on Linux. On Windows use WSL (see the Development section
of the README for details):

- Python tests, with coverage: `wsl -- bash -l scripts/wsl_test.sh`
- Dashboard card (lint, tests, build): `wsl -- bash -l scripts/wsl_card.sh`
- A development Home Assistant in Docker: see `dev/README.md`.

## Rules

- Coverage stays at 100% (line and branch) for Python, including `scripts/`,
  and for the card.
- `ruff check` and `ruff format --check` must pass.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/).
- Add an entry under `## [Unreleased]` in `CHANGELOG.md` for user-visible changes.
- The built card bundle is never committed; CI and the release workflow build it.
- No private data (tokens, account email, maps) in code, fixtures, issues or logs.

## Releasing

Only the repository owner can publish a release. The version is bumped with
`scripts/bump_version.py`; see "Releasing" in the README.
