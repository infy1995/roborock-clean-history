# Contributing

## Development flow

Set up as in the Development section of the README:

- Python tests, with coverage: `pip install -r requirements_test.txt` (Python 3.14),
  then `pytest --cov`.
- Dashboard card: `cd card && npm ci && npm test && npm run build`.

Home Assistant and its tests are supported on Linux and macOS, so on Windows use
WSL. `scripts/wsl_test.sh` and `scripts/wsl_card.sh` are the maintainer's WSL
shortcuts for the same commands; they are not required.

A development Home Assistant in Docker is described in `dev/README.md`.

## Rules

- Coverage stays at 100% (line and branch) for Python (the package and `scripts/`, except the
  dev-only icon generator `scripts/make_icon.py`, which is omitted on purpose)
  and for the card.
- `ruff check` and `ruff format --check` must pass.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/).
- Add an entry under `## [Unreleased]` in `CHANGELOG.md` for user-visible changes.
- The built card bundle is never committed; CI and the release workflow build it.
- No private data (tokens, account email, maps) in code, fixtures, issues or logs.

## Releasing

Only the repository owner can publish a release. The version is bumped with
`scripts/bump_version.py`; see "Releasing" in the README.
