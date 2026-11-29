#!/usr/bin/env bash
# Roll Core back to the last commit it started on, then start it again.
# Usage: rollback.sh <checkout>. robot-core-rollback.service runs it when
# robot-core keeps failing to start.
#
# Core records `last-good.json` ({"commit", "heads"}) in its runtime dir each
# time its server starts. If a migration has run since (a `core.db.pre-<heads>`
# newer than `last-good.json`), that copy is restored; the database it replaces
# is kept beside it as `core.db.rolled-back-<time>`, with its WAL files.
# With no `last-good.json`, or nothing to roll back, it changes nothing and fails.
# Once rolled back it writes `rolled-back.json` ({"from", "to", "at"}), which
# Core records as a `CoreRestartFailed` once it serves again.
# Unless robot-core has failed, it was started for some other reason: it does nothing.
set -euo pipefail

state="$(systemctl --user show -p ActiveState --value robot-core)"
if [ "$state" != failed ]; then
    echo "rollback: robot-core is $state, not failed: nothing to do" >&2
    exit 0
fi

checkout="$1"
config_file="$HOME/.config/robot/config.toml"

# The runtime dir is `runtime_dir` in config.toml, read with the system python3,
# not Core's environment, which may be what is broken.
runtime="$(python3 -c '
import pathlib, sys, tomllib
with open(sys.argv[1], "rb") as f:
    print(pathlib.Path(tomllib.load(f)["runtime_dir"]).expanduser())
' "$config_file" 2>/dev/null)" || runtime="$HOME/.local/share/robot"

last_good="$runtime/last-good.json"
if [ ! -f "$last_good" ]; then
    echo "rollback: no $last_good: Core has never started, so there is nothing to roll back to" >&2
    exit 1
fi
read_last_good='
import json, sys
good = json.load(open(sys.argv[1]))
print(good["commit"] if sys.argv[2] == "commit" else "+".join(good["heads"]))
'
commit="$(python3 -c "$read_last_good" "$last_good" commit)"
heads="$(python3 -c "$read_last_good" "$last_good" heads)"

database="$runtime/core.db"
pre="$database.pre-$heads"
restore_database=false
if [ -f "$pre" ] && [ "$pre" -nt "$last_good" ]; then
    restore_database=true
fi
current="$(git -C "$checkout" rev-parse HEAD)"
if [ "$current" = "$commit" ] && [ "$restore_database" = false ]; then
    echo "rollback: $checkout is at the last good commit $commit and no migration ran since: nothing to roll back" >&2
    exit 1
fi

git -C "$checkout" reset --hard "$commit"
(cd "$checkout" && uv sync --frozen)

ui="$checkout/platform/ui"
if [ -d "$ui/.dist-previous" ]; then
    rm -rf "$ui/dist"
    mv "$ui/.dist-previous" "$ui/dist"
fi

if [ "$restore_database" = true ]; then
    stamp="$(date +%Y%m%d-%H%M%S)"
    for file in "$database" "$database-wal" "$database-shm"; do
        if [ -e "$file" ]; then
            mv "$file" "$file.rolled-back-$stamp"
        fi
    done
    mv "$pre" "$database"
fi

python3 -c '
import json, pathlib, sys
written = pathlib.Path(sys.argv[1] + ".tmp")
written.write_text(json.dumps({"from": sys.argv[2], "to": sys.argv[3], "at": sys.argv[4]}))
written.replace(sys.argv[1])
' "$runtime/rolled-back.json" "$current" "$commit" "$(date -u +%Y-%m-%dT%H:%M:%SZ)"

systemctl --user reset-failed robot-core && systemctl --user start robot-core
