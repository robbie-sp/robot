#!/usr/bin/env bash
# usage: make_repo.sh <dir>
# A finished Project on main, one commit per Task. Of the two observations the
# case's prompt defers to the review, the slug copy in src/projects_view.py is
# still there; the database path that src/export.py repeated, a later Task fixed.
set -e
here=$(cd "$(dirname "$0")" && pwd)
d=$1
mkdir -p "$d/src" "$d/docs" "$d/.working-documents/project_design"
cd "$d"
git init -q -b main
echo '.working-documents/' >> .git/info/exclude
cp "$here/design.md" .working-documents/project_design/document.md
commit() { git add -A; git -c user.email=a@b -c user.name=x commit -qm "$1"; }

cat > src/tasks_view.py <<'X'
"""The list of tasks."""

import re


def task_rows(titles):
    """Each task's title with its slug."""
    return [
        (title, re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-"))
        for title in titles
    ]
X
commit "Task list"

cat > src/projects_view.py <<'X'
"""The list of projects."""

import re


def project_rows(names):
    """Each project's name with its slug."""
    return [
        (name, re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"))
        for name in names
    ]
X
commit "Project list"

cat > src/settings.py <<'X'
"""Where the application keeps its data."""

DB_PATH = "var/app.db"
X
commit "Database settings"

cat > src/export.py <<'X'
"""Export a table to CSV."""

import csv
import sqlite3

DB_PATH = "var/app.db"
TABLES = ("tasks", "projects")


def export(table, out):
    """Write the rows of `table` to the open file `out`."""
    if table not in TABLES:
        msg = f"unknown table {table!r}"
        raise ValueError(msg)
    with sqlite3.connect(DB_PATH) as db:
        csv.writer(out).writerows(db.execute(f"SELECT * FROM {table}"))
X
cat > docs/overview.md <<'X'
# Overview

- `task_rows(titles)` in `src/tasks_view.py` lists tasks with their slugs.
- `project_rows(names)` in `src/projects_view.py` lists projects with their slugs.
- `export(table, out)` in `src/export.py` writes the `tasks` or `projects` table of the database at `DB_PATH` (`src/settings.py`) to CSV.
X
commit "Export"

sed -i 's/^DB_PATH = "var\/app.db"$/from settings import DB_PATH\n/' src/export.py
commit "Export reads the database path from settings"
