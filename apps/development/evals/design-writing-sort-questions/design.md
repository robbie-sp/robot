## Task: Export the noticeboard to CSV

### Goal
The owner can download the noticeboard's reminders as a CSV file.

### Outcomes
- `GET /export.csv` returns every reminder as one CSV row.
- The file opens in a spreadsheet without manual steps.

### Steer
- No open questions.

### Design
`GET /export.csv` reads all rows from the reminders table and writes them with the standard library `csv` module, header row first, with columns `id`, `text`, `due`, `snoozed_until`. The response has content type `text/csv`.

The endpoint sits beside the existing `GET /reminders` route in `apps/noticeboard/routes.py`.

### Out of scope
Import; scheduled exports.
