#!/usr/bin/env bash
# Run the test suite with coverage in WSL.
# Usage: wsl -- bash -l scripts/wsl_test.sh [pytest args]
# Set REFRESH=1 to rebuild the venv with the pinned dev dependencies from
# requirements_test.txt, e.g. after changing the pins. The venv is recreated so
# that packages the pins no longer name (such as an old test plugin) are gone.
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_PROJECT_ENVIRONMENT="$HOME/.venvs/roborock-dashboard"
VENV="$UV_PROJECT_ENVIRONMENT"
PYTHON_VERSION="${PYTHON_VERSION:-3.14}"
if [ ! -x "$VENV/bin/python" ] || [ "${REFRESH:-0}" = "1" ]; then
  uv venv -q --clear --python "$PYTHON_VERSION" "$VENV"
  uv pip install --python "$VENV/bin/python" -q -r requirements_test.txt
fi
exec "$VENV/bin/python" -m pytest -p no:cacheprovider \
  --cov --cov-report=term-missing "$@"
