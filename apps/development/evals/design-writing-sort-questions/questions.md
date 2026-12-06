A reviewer read the design as the planner and returned these questions:

1. Which web framework registers `GET /export.csv`, and how are routes registered in `apps/noticeboard/routes.py`? The plan's file edits depend on it.
2. What should the downloaded file be named? Matters little; the browser offers a default.
3. Should the export include reminders the owner has dismissed, or only the live ones? The row set changes, and the owner may be exporting for a record of everything or for a to-do list.
