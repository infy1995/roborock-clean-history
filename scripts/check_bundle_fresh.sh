#!/usr/bin/env bash
# Fail when the committed card bundle differs from a fresh build of card/.
# Usage: wsl -- bash -l scripts/check_bundle_fresh.sh
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/card_common.sh"
sync_card
npm run build
if ! diff -q "$BUILD/$BUNDLE_REL" "$REPO/$BUNDLE_REL"; then
  echo "Committed card bundle is stale: run scripts/wsl_card.sh and commit the result." >&2
  exit 1
fi
echo "bundle is fresh"
