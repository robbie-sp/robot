---
name: scheduler-weekly-digest
description: Following week's calendar highlights, sent Sundays. Invoked by the scheduler persona only.
---

# Scheduler — weekly-digest

Read before acting:
- Format rules: `scheduler/CONTEXT.md`

**Step 1 — Fetch next week's events**

Google Calendar MCP, primary calendar:
- timeMin: start of Monday of the following week (Europe/London)
- timeMax: end of Sunday of the following week

**Step 2 — Organise and format**

Group by day. Apply highlight rules and format per CONTEXT.md.

**Step 3 — Output result**

Output the weekly digest text. This is your final output — stop here.

If something was degraded but this completed, end with `[WARNING: <detail>]`. If it did not complete, end with `[ERROR: <detail>]` instead. See `robot/logging.md`.
