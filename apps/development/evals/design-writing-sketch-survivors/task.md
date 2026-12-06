## Project goal
Let other Apps ask the noticeboard to show a reminder.

## Tasks
1. Reminder request interface (this Task)

## This Task
Add the interface other Apps use to ask the noticeboard to show a reminder: its text, a due time, and optionally a link. Two shapes are plausible: a Python function `post_reminder(text, due, link=None)` that an App imports and calls in-process, or a JSON file dropped in a shared `requests/` directory that the noticeboard polls and then deletes. Apps today run as separate processes and some are not written in Python. The noticeboard is in `apps/noticeboard/`.
