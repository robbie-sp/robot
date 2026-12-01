#!/usr/bin/env bash
# Update Core's checkout: pull, sync its dependencies, and build and swap in the UI.
# Usage: update.sh <checkout>. Used by install.sh and by Core's restart.
#
# The UI builds into a temporary directory, so a failed build leaves the served
# `dist` untouched. The `dist` it replaces is kept as `.dist-previous`, so a
# reset or a rollback to the previous commit can serve its UI again.
set -euo pipefail

checkout="$1"
ui="$checkout/platform/ui"
extensions="$checkout/apps/development/extensions"

rm -rf "$ui/.dist-previous"

git -C "$checkout" pull --ff-only
(cd "$checkout" && uv sync --frozen)
(cd "$ui" && npm ci)
# The pi extensions Development's review Steps name, at their pinned versions.
# A checkout from before they existed, such as one a rollback left behind, has
# no such directory and needs none.
if [ -d "$extensions" ]; then
    (cd "$extensions" && npm ci)
fi

built="$(mktemp -d "$ui/.dist-build-XXXXXX")"
trap 'rm -rf "$built"' EXIT
(cd "$ui" && npm run build -- --outDir "$(basename "$built")" --emptyOutDir)
if [ -d "$ui/dist" ]; then
    mv "$ui/dist" "$ui/.dist-previous"
fi
mv "$built" "$ui/dist"
