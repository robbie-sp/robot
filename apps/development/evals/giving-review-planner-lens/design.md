## Task: Snooze a reminder

### Goal
A noticeboard user can snooze a reminder so it comes back later instead of being dismissed.

### Outcomes
- A reminder card has a Snooze button. Pressing it hides the card and shows it again after the snooze time.
- The card shows who snoozed it last.

### Design

```mermaid
flowchart LR
  B[Snooze button] -->|POST /reminders/ID/snooze| S[snooze endpoint]
  S --> R[(reminders table: snoozed_until, snoozed_by, snooze_count)]
  T[board refresh] -->|reads snoozed_until| R
```

The reminders table gains three columns: `snoozed_until` (timestamp), `snoozed_by` (user id) and `snooze_count` (integer, incremented on every snooze).

`POST /reminders/{id}/snooze` sets `snoozed_until` to now plus the snooze time, sets `snoozed_by` to the caller, and increments `snooze_count`. It returns the updated reminder.

The board refresh hides every reminder whose `snoozed_until` is in the future. The card renders the text "Snoozed" on a hidden-then-returned reminder.

### Out of scope
Recurring reminders; notification delivery.
