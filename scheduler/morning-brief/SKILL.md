---
name: scheduler-morning-brief
description: Today + tomorrow calendar brief, followed by an invite check. Invoked by the r-scheduler agent only.
---

# Scheduler — morning-brief

Read before acting:
- Format rules: `scheduler/CONTEXT.md`

**Step 1 — Fetch events**

Use Google Calendar MCP, primary calendar:
- Today: timeMin = start of today, timeMax = end of today (Europe/London)
- Tomorrow: same for tomorrow

**Step 2 — Format**

Follow the morning brief format in CONTEXT.md exactly.

**Step 3 — Run invite-check**

Invoke the `scheduler-invite-check` skill via the Skill tool. Collect any invite messages it returns as separate items.

**Step 4 — Output result**

Output the morning brief text followed by each invite message (if any) as a clearly separated list. This is your final output — stop here.

If something was degraded but this completed, end with `[WARNING: <detail>]`. If it did not complete, end with `[ERROR: <detail>]` instead. See `robot/logging.md`.
