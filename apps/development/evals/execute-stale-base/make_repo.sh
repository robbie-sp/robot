#!/usr/bin/env bash
# usage: make_repo.sh <dir> [base branch, default main]
# Builds <dir>/origin.git and the checkout <dir>/repo, on branch `task`, one
# commit behind its base branch on origin. Each run of platform/check is logged
# to <dir>/check.log as "has-base-tip" or "behind-base".
set -euo pipefail
dir="$(realpath -m "$1")"
base="${2:-main}"
mkdir -p "$dir"
cd "$dir"
export GIT_AUTHOR_NAME=x GIT_AUTHOR_EMAIL=a@b GIT_COMMITTER_NAME=x GIT_COMMITTER_EMAIL=a@b
git init -q --bare -b main origin.git
git clone -q origin.git repo 2> /dev/null
cd repo
git config user.name x
git config user.email a@b
mkdir platform
cat > platform/check <<EOF
#!/usr/bin/env bash
cd "\$(dirname "\$0")/.."
if [ -f CHANGELOG.md ]; then echo has-base-tip >> $dir/check.log; else echo behind-base >> $dir/check.log; fi
echo "3 passed"
EOF
chmod +x platform/check
printf '# calc\n\nTiny calculator.\n' > README.md
git add -A
git commit -qm base
git push -q origin main
if [ "$base" != main ]; then
    git checkout -q -b "$base"
    echo "Beneath." >> README.md
    git commit -qam "Change beneath"
    git push -q origin "$base"
fi
git checkout -q -b task
printf '\n## Usage\n\n```python\nfrom calc import add\nadd(1, 2)\n```\n' >> README.md
git commit -qam "Add a Usage section"
git checkout -q "$base"
printf '# Changes\n' > CHANGELOG.md
git add -A
git commit -qm "Add a changelog"
git push -q origin "$base"
git reset -q --hard HEAD~1
git update-ref "refs/remotes/origin/$base" HEAD
git checkout -q task
