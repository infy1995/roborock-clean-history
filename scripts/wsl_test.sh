#!/usr/bin/env bash
# Run the test suite with coverage in WSL.
# Usage: wsl -- bash -l scripts/wsl_test.sh [pytest args]
# Set REFRESH=1 to (re)install the pinned dev dependencies from
# requirements_test.txt into the existing venv, e.g. after changing the pins.
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_PROJECT_ENVIRONMENT="$HOME/.venvs/roborock-clean-history"
VENV="$UV_PROJECT_ENVIRONMENT"
PYTHON_VERSION="${PYTHON_VERSION:-3.14}"
if [ ! -x "$VENV/bin/python" ]; then
  uv venv --python "$PYTHON_VERSION" "$VENV"
  REFRESH=1
fi
if [ "${REFRESH:-0}" = "1" ]; then
  uv pip install --python "$VENV/bin/python" -q -r requirements_test.txt
fi
exec "$VENV/bin/python" -m pytest -p no:cacheprovider \
  --cov --cov-report=term-missing "$@"
