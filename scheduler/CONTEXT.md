# Scheduler Domain Context

Context for the scheduler skill. Read this before running any scheduler mode.

---

## Calendar

- **Use:** Primary Google Calendar only
- **Connector:** Google Calendar MCP (connected)
- **Timezone:** Europe/London

---

## Morning brief format

Plain text, no markdown. WhatsApp renders asterisks and hyphens as literal characters.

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

One WhatsApp message per pending invite (send separately, not batched):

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

When Rob asks a scheduling question via WhatsApp:
- Keep replies concise — one or two lines for simple answers
- For free slot queries: offer 2–3 specific options, not a list of every gap
- For event creation: confirm what was created (name, date, time) in one line
- For rescheduling: confirm old time → new time in one line
- If ambiguous, ask one clarifying question only
