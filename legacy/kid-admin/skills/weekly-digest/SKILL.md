---
name: kid-admin-weekly-digest
description: Week-ahead kids section — clubs, homework due, deadlines, diary items — appended to the scheduler's Sunday weekly digest.
---

# Kid-admin — weekly-digest

Read before acting:
- Format rules: [CONTEXT.md](../../CONTEXT.md)

**Step 1 — Run email-scan**

Invoke the `kid-admin-email-scan` skill via the Skill tool. Collect its
`open_items` and any new diary items.

**Step 2 — Select the week ahead**

From `open_items`, select anything with a `deadline_date` or
`event_date` falling within the following Monday–Sunday window
(Europe/London), plus any club/homework items relevant to that week.

**Step 3 — Format**

Follow the weekly-digest section format in CONTEXT.md. If nothing was
selected in Step 2, output nothing and stop here.

**Step 4 — Output result**

Output the kids-section text.
