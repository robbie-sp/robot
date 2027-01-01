# Scheduler Domain Context

Shared context for the scheduler domain: the `r-scheduler` agent
(`.claude/agents/r-scheduler.md`) and its four mode skills
(`.claude/skills/scheduler-{morning-brief,invite-check,weekly-digest,handle-request}/SKILL.md`).
Read this before running any mode — it holds Rob's calendar preferences and
the format rules each mode follows, so those don't get restated per-skill.
Also check `scheduler-memory.md` (Drive, `Robot State` folder) for recent
short-term notes not yet folded in here — see `robot/memory.md`.

---

## Learned

Facts promoted from `scheduler-memory.md` via monthly consolidation (see
`robot/memory.md`). Format: `- [YYYY-MM-DD] <fact>`.

---

## Calendar

- **Use:** Primary Google Calendar only
- **Connector:** Google Calendar MCP (connected)
- **Timezone:** Europe/London

## State I/O

`scheduler-state.json` is read/written via the direct Drive API script (`robot/scripts/drive_client.py`), not the Drive MCP connector — see `robot/drive-state-io.md` for the procedure, and `fitness/CONTEXT.md` § Data sources & auth for the `GOOGLE_SERVICE_ACCOUNT_JSON` credential detail (same credential, don't restate it here).

**Incident, 2026-08-05:** `respond_to_event` (write) failed with a 403 while `get_event` (read) on the same connector succeeded moments earlier — the connector's original consent had only ever covered read, not write. Fixed by fully disconnecting and reconnecting the connector via claude.ai connector settings (not by a Claude Code permission toggle, which didn't help). See `robot/ARCHITECTURE.md` → Platform → "Connector auth failures — 401 vs 403" for the general diagnostic principle this confirmed.

---

## Morning brief format

*Used by `scheduler-morning-brief`.*

Plain text, no markdown. The messenger channel renders asterisks and hyphens as literal characters (formatting is available but not used yet — see `.claude/skills/r-messenger/SKILL.md`).

Structure:
```
Today, [Day Date]:
[time] – [event name] ([location or link if present])
[time] – [event name]
...

Tomorrow, [Day Date]:
[time] – [event name]
...
```

- If there are no events for today or tomorrow, say so in one line.
- Flag back-to-backs: if two events overlap or have <15 min between them, add "(tight)" after the later one.
- Flag long gaps (>3h free during working hours, 9am–6pm) only if there are 2+ events that day.
- Do not include all-day events unless they are clearly significant (e.g. "Holiday", "Out of office"). Skip birthdays, generic all-day blocks.

---

## Weekly digest format (Sunday 2pm)

*Used by `scheduler-weekly-digest`.*

Plain text, no markdown.

Structure:
```
Week ahead: [Mon date] – [Sun date]

[Day]: [headline summary — busy / light / free]
  Key: [event], [event]

[Day]: ...

Heads up:
• Early start: [event] at [time] on [day]
• Late finish: [event] until [time] on [day]
• Back-to-back: [day] looks packed
```

Highlight rules:
- **Early start:** any event before 9am
- **Late finish:** any event ending after 7pm
- **Back-to-back day:** 3 or more events with <30 min gaps between them
- **Light day:** 0–1 events
- **Free day:** no events at all

Keep the whole message under ~25 lines. Prioritise days with notable things; days with no events can be skipped or listed as "Free".

---

## Invite check format

*Used by `scheduler-invite-check`.*

One message per pending invite (send separately, not batched):

```
Invite: [event name]
[Date], [time] – [time]
Organiser: [name]
[Location if present]
[Conflict warning if applicable: "⚠ Clashes with [existing event] at [time]"]

Accept or decline?
```

Rob's reply will be "accept" or "decline" (or similar natural language). Act immediately and confirm:
```
Done — [accepted/declined] "[event name]".
```

---

## Scheduling request handling

*Used by `scheduler-handle-request`.*

When Rob asks a scheduling question via r-messenger:
- Keep replies concise — one or two lines for simple answers
- For free slot queries: offer 2–3 specific options, not a list of every gap
- For event creation: confirm what was created (name, date, time) in one line
- For rescheduling: confirm old time → new time in one line
- If ambiguous, ask one clarifying question only
