#!/usr/bin/env bash
# Regenerate src/api.ts from Core's OpenAPI schema.
# With --check, regenerate to a temp file and fail if it differs from src/api.ts.
set -euo pipefail
ui_dir="$(cd "$(dirname "$0")/.." && pwd)"
repo_root="$(cd "$ui_dir/../.." && pwd)"

work_dir="$(mktemp -d)"
trap 'rm -rf "$work_dir"' EXIT

(cd "$repo_root" && uv run python -m core.client.openapi) > "$work_dir/openapi.json"

if [ "${1:-}" = "--check" ]; then
    "$ui_dir/node_modules/.bin/openapi-typescript" "$work_dir/openapi.json" -o "$work_dir/api.ts" > /dev/null
    if ! diff -u "$ui_dir/src/api.ts" "$work_dir/api.ts"; then
        echo "src/api.ts is stale: run 'npm run gen-api' in platform/ui" >&2
        exit 1
    fi
else
    "$ui_dir/node_modules/.bin/openapi-typescript" "$work_dir/openapi.json" -o "$ui_dir/src/api.ts"
fi
