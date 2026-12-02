# Roborock Clean History

Home Assistant custom integration that adds cleaning history on top of the
core Roborock integration.

This project is unofficial and is not affiliated with, endorsed by, or
sponsored by Roborock.

## Installation

Not published yet. Once released, add this repository to HACS as a custom
repository (category: Integration) and install it from there.

## What it will do

- Read cleaning history from the vacuums already set up in the core `roborock`
  integration, without sending any commands to the devices.
- Expose that history in Home Assistant and in a Lovelace card.

## Development

Tests run on Linux (WSL) only, with `scripts/wsl_test.sh`. The script creates
a virtual environment outside the repository and installs the dev
dependencies.

The test environment uses Python 3.14 (the latest `pytest-homeassistant-custom-component`
release installs and runs on it, so no older interpreter had to be pinned). Override
with `PYTHON_VERSION` if needed.

The card bundle is not committed; run `scripts/wsl_card.sh` to build it before
copying the integration into Home Assistant. Without it the integration still
loads, but the dashboard card is missing.
