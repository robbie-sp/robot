## Project goal
Let other Apps ask the noticeboard to show a reminder.

## Tasks
1. Reminder request interface (this Task)

## This Task
Add the interface other Apps use to ask the noticeboard to show a reminder: its text, a due time, and optionally a link. Apps run as separate processes and some are not written in Python. Two shapes are plausible and both work across processes: a JSON file dropped in a shared `requests/` directory that the noticeboard polls and then deletes, or a local HTTP endpoint `POST /reminders` on the noticeboard that takes the same JSON. The noticeboard is in `apps/noticeboard/`.
