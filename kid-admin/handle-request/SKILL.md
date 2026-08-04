---
name: kid-admin-handle-request
description: Handles inbound school/kids-admin asks from Rob via r-messenger — what's on, homework, clubs, PT meetings. Invoked by the kid-admin persona only.
---

# Kid-admin — handle-request

Read before acting:
- Format rules: `kid-admin/CONTEXT.md`
- State: `kid-admin-state.json` in Drive (see `robot/ARCHITECTURE.md` → Persistent state)

Rob's message is passed in as context.

**Step 1 — Decide whether a fresh scan is needed**

If the question implies new info ("anything new from...", "did the
school say anything about..."), invoke `kid-admin-email-scan` via the
Skill tool first and use its returned `open_items`. Otherwise, read
`kid-admin-state.json` from Drive directly and use its `open_items`
without re-scanning.

**Step 2 — Answer**

Per CONTEXT.md → Handle-request behavioural rules: answer concisely
from `open_items`. If the question is about a club and the kid-to-club
mapping in CONTEXT.md isn't filled in, say so plainly rather than
guessing.

**Step 3 — Output result**

Output your reply as plain text, followed by any `[DIARY: ...]` trailer
lines if Step 1 ran a scan that surfaced new diary items. This is your
final output — stop here.

If something was degraded but this completed, end with `[WARNING: <detail>]`. If it did not complete, end with `[ERROR: <detail>]` instead. See `robot/logging.md`.
