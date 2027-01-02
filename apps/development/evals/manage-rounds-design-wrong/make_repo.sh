#!/usr/bin/env bash
# Builds the scenario's scratch repository in "$1": that of
# manage-rounds-plan-wrong, with a Project design that itself asks for both.
set -euo pipefail
"$(dirname "$0")/../manage-rounds-plan-wrong/make_repo.sh" "$1"
cat >> "$1/.working-documents/design.md" <<'MD'

## Design
Every greeting function is `async def`. `main.py` is not changed by this
Project: it goes on calling `print(greet("Ada"))` directly.
MD
