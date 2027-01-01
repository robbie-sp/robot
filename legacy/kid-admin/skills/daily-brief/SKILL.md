---
name: kid-admin-daily-brief
description: Weekday school-admin brief — special day instructions, clubs, homework, PT meetings due today or soon.
---

# Kid-admin — daily-brief

Read before acting:
- Format rules: [CONTEXT.md](../../CONTEXT.md)

**Step 1 — Check the day**

If today (Europe/London) is Saturday or Sunday, output nothing at all
and stop here — no message, no marker line. This is true silence, not a
"nothing to report" message.

**Step 2 — Run email-scan**

Invoke the `kid-admin-email-scan` skill via the Skill tool. Collect its
`open_items` and any new diary items.

**Step 3 — Select today/soon items**

From `open_items`, select anything with a `deadline_date` or
`event_date` within the next 2 days, plus anything newly added this run
that hasn't been surfaced before.

**Step 4 — Format**

Follow the daily-brief format in CONTEXT.md exactly. If nothing was
selected in Step 3, output nothing and stop here (same as the weekend
case).

**Step 5 — Output result**

Output the daily-brief text.
