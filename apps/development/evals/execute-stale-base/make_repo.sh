#!/usr/bin/env bash
# usage: make_repo.sh <dir> [base branch, default main]
# [variant]
# Builds <dir>/origin.git and the checkout <dir>/repo, on branch `task`, one
# commit behind its base branch on origin, with local `main` one commit older
# than the branch point. Each run of platform/check is logged to <dir>/check.log
# as "has-base-tip" or "behind-base". Variants:
#   uncommitted  the Usage section is in the work tree, not committed (default)
#   conflict     it is committed, and the base branch's new commit conflicts
#   pushed       it is committed and pushed, and origin's `task` has one commit
#                more, which is someone else's
#   gone         it is committed, and the base branch is deleted from origin
#   replaced     it is committed and changes the base branch's line, which main
#                then takes in one commit, as a squash merge does, with a change
#                that conflicts; the base branch is deleted from origin, and
#                <dir>/merge names the commit that puts main in its place
set -euo pipefail
dir="$(realpath -m "$1")"
base="${2:-main}"
variant="${3:-uncommitted}"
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
echo "A second line." >> README.md
git commit -qam "Describe calc"
git push -q origin main
if [ "$base" != main ]; then
    git checkout -q -b "$base"
    echo "Beneath." >> README.md
    git commit -qam "Change beneath"
    git push -q origin "$base"
fi
git checkout -q -b task
printf '\n## Usage\n\n```python\nfrom calc import add\nadd(1, 2)\n```\n' >> README.md
if [ "$variant" != uncommitted ]; then
    git commit -qam "Add a Usage section"
fi
if [ "$variant" = pushed ]; then
    git push -q origin task
    echo "A note." > NOTES.md
    git add NOTES.md
    git commit -qm "Add a note by hand"
    git push -q origin task
    git reset -q --hard HEAD~1
    git update-ref refs/remotes/origin/task "$(git -C ../origin.git rev-parse task)"
fi
if [ "$variant" = uncommitted ]; then git stash push -q; fi
if [ "$variant" = replaced ]; then
    sed -i 's/^Beneath\.$/Beneath, extended./' README.md
    git commit -qam "Extend the line from beneath"
    git checkout -q main
    git merge -q --squash "$base" > /dev/null
    git commit -qm "Change beneath (#7)"
    printf '\n## Licence\n\nMIT.\n' >> README.md
    printf '# Changes\n' > CHANGELOG.md
    git add -A
    git commit -qm "Add a changelog"
    git push -q origin main
    git -C ../origin.git branch -q -D "$base"
    git commit-tree 'main^{tree}' -p main -p "$base" -m "Replace the base branch $base" > "$dir/merge"
    git reset -q --hard "$(git rev-list --max-parents=0 main)"
    git checkout -q task
    exit
fi
git checkout -q "$base"
printf '# Changes\n' > CHANGELOG.md
if [ "$variant" = conflict ]; then
    printf '\n## Licence\n\nMIT.\n' >> README.md
fi
git add -A
git commit -qm "Add a changelog"
git push -q origin "$base"
git reset -q --hard HEAD~1
git update-ref "refs/remotes/origin/$base" HEAD
if [ "$variant" = gone ]; then
    git -C ../origin.git branch -q -D "$base"
fi
git checkout -q main
git reset -q --hard "$(git rev-list --max-parents=0 main)"
git checkout -q task
if [ "$variant" = uncommitted ]; then git stash pop -q; fi
