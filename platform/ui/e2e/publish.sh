#!/usr/bin/env bash
# Publish the visual record to the orphan branch `visual-record`, under <slug>/<label>/, and print
# blob URLs pinned to the commit. Usage: e2e/publish.sh <slug> [record-dir]
# The working tree and current branch are never touched: it commits from a temporary worktree.
set -euo pipefail

slug="${1:-}"
record="${2:-$(dirname "$0")/../visual-record}"
branch="visual-record"

[[ "$slug" =~ ^[a-z0-9-]+$ ]] || { echo "slug must match [a-z0-9-]+" >&2; exit 2; }
[[ -d "$record" ]] || { echo "no record directory: $record" >&2; exit 2; }
record="$(cd "$record" && pwd)"

labels=()
for label in before after; do
  compgen -G "$record/$label/*.png" >/dev/null && labels+=("$label")
done
[[ ${#labels[@]} -gt 0 ]] || { echo "no screenshots under $record/{before,after}" >&2; exit 2; }

root="$(git rev-parse --show-toplevel)"
cd "$root"
tmp="$(mktemp -d)"
trap 'git worktree remove --force "$tmp/wt" 2>/dev/null || true; rm -rf "$tmp"' EXIT

git fetch -q origin "$branch" 2>/dev/null || true
if git show-ref -q --verify "refs/remotes/origin/$branch"; then
  git worktree add -q -B "$branch" "$tmp/wt" "origin/$branch"
else
  git worktree add -q --detach "$tmp/wt"
  git -C "$tmp/wt" checkout -q --orphan "$branch"
  git -C "$tmp/wt" rm -rfq --ignore-unmatch . 
fi

for label in "${labels[@]}"; do
  rm -rf "$tmp/wt/$slug/$label"
  mkdir -p "$tmp/wt/$slug/$label"
  cp "$record/$label"/*.png "$tmp/wt/$slug/$label/"
  # Traces are copied beside the screenshots, one zip per test.
  for zip in "$record/$label"/trace/*/trace.zip; do
    [[ -f "$zip" ]] && cp "$zip" "$tmp/wt/$slug/$label/$(basename "$(dirname "$zip")").zip"
  done
done

git -C "$tmp/wt" add -A "$slug"
git -C "$tmp/wt" -c user.name="${GIT_AUTHOR_NAME:-visual-record}" -c user.email="${GIT_AUTHOR_EMAIL:-visual-record@localhost}" \
  commit -q --allow-empty -m "Visual record: $slug"
sha="$(git -C "$tmp/wt" rev-parse HEAD)"
git -C "$tmp/wt" push -q origin "$branch"

remote="$(git remote get-url origin)"
repo="$(echo "$remote" | sed -E 's#^(git@github.com:|https://github.com/)##; s#\.git$##')"
for label in "${labels[@]}"; do
  for file in "$tmp/wt/$slug/$label"/*.png; do
    echo "https://github.com/$repo/blob/$sha/$slug/$label/$(basename "$file")?raw=true"
  done
done
