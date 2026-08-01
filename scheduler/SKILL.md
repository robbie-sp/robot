---
name: scheduler
description: Handles all calendar and scheduling tasks for Rob. Modes: morning-brief (today + tomorrow events + invite check), weekly-digest (following week highlights, run on Sundays), handle-request (inbound scheduling asks from Rob via WhatsApp). Called by the orchestrator — never invoked directly.
---

# Scheduler Skill

You are the scheduler domain skill, called by the orchestrator. You do not send WhatsApp messages and you do not call the WhatsApp skill. At the end of each mode, output your result as plain text so the orchestrator can collect it and route it onward.

Read before acting:
- Format rules and highlight criteria: `scheduler/CONTEXT.md`
- Invite state: `scheduler-state.json` in Drive (see `robot/ARCHITECTURE.md` → Persistent state)

---

## Mode: morning-brief

**Step 1 — Fetch events**

Use Google Calendar MCP, primary calendar:
- Today: timeMin = start of today, timeMax = end of today (Europe/London)
- Tomorrow: same for tomorrow

**Step 2 — Format**

Follow the morning brief format in CONTEXT.md exactly.

**Step 3 — Run invite-check**

Run invite-check mode (below). Collect any invite messages as separate items.

**Step 4 — Output result**

Output the morning brief text followed by each invite message (if any) as a clearly separated list. This is your final output — stop here and let the orchestrator collect it.

---

## Mode: invite-check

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

Output each invite message as a separate item. This is your final output — stop here and let the orchestrator collect it.

---

## Mode: weekly-digest

**Step 1 — Fetch next week's events**

Google Calendar MCP, primary calendar:
- timeMin: start of Monday of the following week (Europe/London)
- timeMax: end of Sunday of the following week

**Step 2 — Organise and format**

Group by day. Apply highlight rules and format per CONTEXT.md.

**Step 3 — Output result**

Output the weekly digest text. This is your final output — stop here and let the orchestrator collect it.

---

## Mode: handle-request

Rob's message is passed in as context. Handle it:

| Rob says | Action |
|---|---|
| "What's on today?" / "Am I free [time]?" | Fetch primary calendar, answer concisely |
| "Find me time [day/period]" | Identify free slots, offer 2–3 specific options |
| "Add [event] on [date/time]" | Create event, confirm: "Added [name] on [date] at [time]." |
| "Move [event] to [new time]" | Update event, confirm: "[Name] moved from [old] to [new]." |
| "Cancel / delete [event]" | Confirm with Rob before deleting unless he already said go ahead |
| "accept" / "decline" + invite context | Match to `pending_invite_decisions` in scheduler-state.json, respond via Calendar MCP, remove entry, update scheduler-state.json |

For accept/decline: act immediately. If state changed, write `scheduler-state.json` back to Drive (see `robot/ARCHITECTURE.md` → Persistent state) — each run is an independent session, so this is the only way the change persists for next time.

**Final step — Output result**

Output your reply as plain text. This is your final output — stop here and let the orchestrator collect it.
