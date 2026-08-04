---
name: scheduler-handle-request
description: Handles inbound scheduling asks from Rob via r-messenger — questions, event creation/rescheduling/cancellation, invite accept/decline. Invoked by the r-scheduler agent only.
---

# Scheduler — handle-request

Read before acting:
- Format rules: `scheduler/CONTEXT.md`
- Invite state: `scheduler-state.json` in Drive (see `robot/ARCHITECTURE.md` → Persistent state)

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

Output your reply as plain text. This is your final output — stop here.

If something was degraded but this completed, end with `[WARNING: <detail>]`. If it did not complete, end with `[ERROR: <detail>]` instead. See `robot/logging.md`.
