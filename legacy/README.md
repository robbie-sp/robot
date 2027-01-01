# Legacy assistants

The behaviour of the scheduler, kid-admin and fitness assistants, which ran as Claude Code Routines. Nothing here runs: the Routines are off. It is the source for building each as an app ([migration](../docs/roadmap/migration.md)); delete a domain's folder when its app carries it.

| Domain | Rules and formats | Procedures |
|---|---|---|
| Scheduler | [scheduler/CONTEXT.md](scheduler/CONTEXT.md) | [scheduler/skills/](scheduler/skills/) |
| Kid admin | [kid-admin/CONTEXT.md](kid-admin/CONTEXT.md) | [kid-admin/skills/](kid-admin/skills/) |
| Fitness | [fitness/CONTEXT.md](fitness/CONTEXT.md) | [fitness/skills/](fitness/skills/) |

## Schedule

Local time (Europe/London).

| When | What |
|---|---|
| Weekdays 07:30 | Morning brief, invite check, kid-admin daily brief |
| Weekends 08:30 | Morning brief, invite check |
| Sunday 14:00 | Scheduler weekly digest, with the kid-admin section after it |
| Sunday 17:30 | Fitness weekly review, then the week proposal (evening by preference) |
| 1st of the month 10:00 | Fold short-term notes into each domain's durable facts |

A diary item kid-admin finds goes to the scheduler to add to the calendar, once. Each approved session of a fitness proposal is booked the same way.

## State and credentials

State is in the Google Drive folder `Robot State` (ID `1lwoEKtfoVlacCcZ2PurfS_Gvp8wf1uQv`): `scheduler-state.json`, `kid-admin-state.json`, `fitness-log.json` and a `<domain>-memory.md` of short-term notes per domain.

[`drive_client.py`](drive_client.py) reads and updates those files in place, with the packages in [`requirements.txt`](requirements.txt). It authenticates as a service account whose key is the `GOOGLE_SERVICE_ACCOUNT_JSON` variable. A service account cannot create or trash a file on a personal Google account; only the owner's identity can.

Calendar (primary calendar, read and write) and Gmail (read only) are reached through Google connectors. A 403 on a write while reads work means the grant never included the write scope: revoke and grant it again, since a plain reconnect reuses the old consent.
