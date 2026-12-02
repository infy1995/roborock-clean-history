# Sourced by wsl_card.sh. Not meant to run on its own.
# Copies the card sources outside the repository so the Windows checkout is never
# touched by node_modules, then installs the locked dependencies there.
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD="$HOME/.cache/wsl-builds/roborock-clean-history"
BUNDLE_REL="custom_components/roborock_clean_history/frontend/roborock-clean-history-card.js"
export PATH="$HOME/.local/bin:$PATH"

sync_card() {
  mkdir -p "$BUILD/card" "$BUILD/$(dirname "$BUNDLE_REL")"
  # Mirror the sources; keep node_modules between runs for speed.
  find "$BUILD/card" -mindepth 1 -maxdepth 1 ! -name node_modules -exec rm -rf {} +
  (cd "$REPO/card" && tar --exclude=node_modules --exclude=dist --exclude=coverage -cf - .) \
    | tar -xf - -C "$BUILD/card"
  # The card build reads its version from the integration manifest.
  mkdir -p "$BUILD/custom_components/roborock_clean_history"
  cp "$REPO/custom_components/roborock_clean_history/manifest.json" \
    "$BUILD/custom_components/roborock_clean_history/manifest.json"
  cd "$BUILD/card"
  if [ -f package-lock.json ]; then
    npm ci --no-audit --no-fund
  else
    npm install --no-audit --no-fund
    cp package-lock.json "$REPO/card/package-lock.json"
  fi
}
