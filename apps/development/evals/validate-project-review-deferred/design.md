# Lists and export for tasks and projects

## Goal

Tasks and projects each have a list whose rows carry a URL-safe slug, and the stored rows can be exported.

## Design

- `src/tasks_view.py` lists tasks, each with the slug of its title.
- `src/projects_view.py` lists projects, each with the slug of its name.
- A slug is lower case, with each run of other characters than letters and digits replaced by one hyphen, and no hyphen at either end.
- `src/settings.py` holds the path of the database.
- `src/export.py` writes the rows of a table of that database to a CSV file.
- `docs/overview.md` describes the three modules a user calls.
