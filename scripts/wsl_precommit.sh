#!/usr/bin/env bash
# Run the pre-commit hooks on all files in WSL, on a Windows checkout.
# Usage: wsl -- bash -l scripts/wsl_precommit.sh [pre-commit run args]
# Uses the venv of scripts/wsl_test.sh (create it with that script first, with
# REFRESH=1 after a change of the pins). Unlike the tests it runs in the working
# tree itself, because some hooks fix the files they check.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
VENV="$HOME/.venvs/roborock-dashboard"
if [ ! -x "$VENV/bin/pre-commit" ]; then
  echo "pre-commit is missing; run REFRESH=1 scripts/wsl_test.sh first" >&2
  exit 1
fi
cd "$REPO"
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY
# In a worktree made on Windows, .git names the git directory by a Windows path.
if [ -f .git ]; then
  gitdir="$(sed -n 's/^gitdir: //p' .git | tr -d '\r')"
  if [[ "$gitdir" =~ ^[A-Za-z]: ]]; then
    GIT_DIR="$(wslpath -u "$gitdir")"
    export GIT_DIR GIT_WORK_TREE="$REPO"
  fi
fi
# The checkout has the line endings of Git for Windows; without this setting git
# in WSL reports every such file as changed.
if [[ "$REPO" == /mnt/* ]]; then
  export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.autocrlf GIT_CONFIG_VALUE_0=true
fi
export PATH="$VENV/bin:$PATH"
exec pre-commit run --all-files "$@"
