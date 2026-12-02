#!/usr/bin/env bash
# Lint, type-check, test and build the dashboard card in WSL, then copy the bundle back.
# Usage: wsl -- bash -l scripts/wsl_card.sh
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/card_common.sh"
sync_card
npm run verify
cp "$BUILD/$BUNDLE_REL" "$REPO/$BUNDLE_REL"
echo "bundle updated: $BUNDLE_REL"
