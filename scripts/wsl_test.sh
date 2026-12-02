#!/usr/bin/env bash
# Run the test suite in WSL. Usage: wsl -- bash -l scripts/wsl_test.sh [pytest args]
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_PROJECT_ENVIRONMENT="$HOME/.venvs/roborock-clean-history"
VENV="$UV_PROJECT_ENVIRONMENT"
PYTHON_VERSION="${PYTHON_VERSION:-3.14}"
if [ ! -x "$VENV/bin/python" ]; then
  uv venv --python "$PYTHON_VERSION" "$VENV"
  uv pip install --python "$VENV/bin/python" -q \
    pytest-homeassistant-custom-component ruff python-roborock
fi
exec "$VENV/bin/python" -m pytest -p no:cacheprovider "$@"
