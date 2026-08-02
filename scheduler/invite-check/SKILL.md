---
name: scheduler-invite-check
description: Finds pending calendar invites not yet asked about and prepares accept/decline prompts. Invoked by the scheduler persona only.
---

# Scheduler — invite-check

Read before acting:
- Format rules: `scheduler/CONTEXT.md`
- Invite state: `scheduler-state.json` in Drive (see `robot/ARCHITECTURE.md` → Persistent state)

**Step 1 — Read scheduler-state.json** from Drive (see `robot/ARCHITECTURE.md` → Persistent state)

**Step 2 — Fetch pending invites**

Use Google Calendar MCP: list events on primary calendar where attendance status is `needsAction`. Look ahead 60 days.

**Step 3 — Filter**

Remove any event ID already in `asked_invite_ids`. If nothing remains, output nothing and stop.

**Step 4 — Check conflicts**

For each new invite, check if the proposed time overlaps with any existing accepted event on the primary calendar.

**Step 5 — Format**

Follow the invite format in CONTEXT.md. One message per invite.

**Step 6 — Update scheduler-state.json**

Add new invite IDs to `asked_invite_ids`. Add each to `pending_invite_decisions`:
```json
{ "event_id": "...", "event_name": "...", "event_time": "..." }
```

Write the updated file to Drive (see `robot/ARCHITECTURE.md` → Persistent state). Each run is an independent session with no memory of prior runs — the only continuity is this file in Drive.

**Step 7 — Output result**

Output each invite message as a separate item. This is your final output — stop here.

If something was degraded but this completed, end with `[WARNING: <detail>]`. If it did not complete, end with `[ERROR: <detail>]` instead. See `robot/logging.md`.
