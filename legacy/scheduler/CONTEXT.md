# Scheduler

Calendar preferences and message formats. The procedures are in [`skills/`](skills/); state is `scheduler-state.json` ([legacy README](../README.md#state-and-credentials)).

## Calendar

Primary Google Calendar only, Europe/London.

## Message style

Plain text, no markdown.

## Morning brief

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
- Leave out all-day events unless clearly significant (e.g. "Holiday", "Out of office"). Skip birthdays and generic all-day blocks.

## Weekly digest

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

- **Early start:** any event before 9am
- **Late finish:** any event ending after 7pm
- **Back-to-back day:** 3 or more events with <30 min gaps between them
- **Light day:** 0–1 events
- **Free day:** no events at all

Keep the whole message under about 25 lines. Prioritise days with notable things; days with no events can be skipped or listed as "Free".

## Invite check

One message per pending invite, not batched:

```
Invite: [event name]
[Date], [time] – [time]
Organiser: [name]
[Location if present]
[Conflict warning if applicable: "⚠ Clashes with [existing event] at [time]"]

Accept or decline?
```

The reply is "accept" or "decline" in natural language. Act at once and confirm:

```
Done — [accepted/declined] "[event name]".
```

## Scheduling requests

- Keep replies to one or two lines for simple answers.
- Free slot queries: offer 2–3 specific options, not every gap.
- Event creation: confirm name, date and time in one line.
- Rescheduling: confirm old time → new time in one line.
- If ambiguous, ask one clarifying question.
