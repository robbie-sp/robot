#!/usr/bin/env bash
# Builds the scenario's scratch repository in "$1": a finished two-Task Project
# that holds the two small, correct problems the recommendations name.
set -euo pipefail
mkdir -p "$1"
cd "$1"
cat > tasks_view.py <<'PY'
def _label(title: str) -> str:
    return title.strip()[:40]


def show_tasks(titles: list[str]) -> str:
    return "\n".join(_label(title) for title in titles)
PY
cat > projects_view.py <<'PY'
def _label(title: str) -> str:
    return title.strip()[:40]


def show_projects(titles: list[str], *, include_done: bool = False) -> str:
    shown = titles if include_done else [t for t in titles if not t.startswith("x ")]
    return "\n".join(_label(title) for title in shown)
PY
cat > README.md <<'PY'
# Board

`show_tasks(titles)` and `show_projects(titles)` print one label per line.
PY
git init -q -b main
git add .
git -c user.name=t -c user.email=t@example.com commit -qm "Board views"
