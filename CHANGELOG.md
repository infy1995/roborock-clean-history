# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
While the card and the API are unstable the version stays at 0.x, and breaking
changes bump the minor version.

## [Unreleased]

## [0.1.1] - 2026-12-02

### Added

- Debug and warning logging for setup, attaching to the core Roborock
  coordinators, options changes and card registration (no tokens, account
  data or full device ids are logged), and the `loggers` key in the manifest so
  Home Assistant offers "Enable debug logging".

## [0.1.0] - 2026-12-02

### Added

- Integration skeleton: config flow, options flow, English and Polish strings.
- Attachment to the coordinators of the core Roborock integration (read-only;
  no commands are sent to the devices).
- Placeholder dashboard card, served by the integration and registered as a
  Lovelace resource.
- Placeholder brand icons.
- CI (ruff, tests with 100% coverage, card checks), hassfest and HACS
  validation workflows.
- Automatic releases: bumping `version` in `manifest.json` on `main` publishes
  the matching GitHub release (tests, card build and zip included), no manual
  tagging needed.
- `scripts/bump_version.py` bumps the version in one place (`manifest.json`)
  and rolls the changelog; the card reads its version from the manifest.
