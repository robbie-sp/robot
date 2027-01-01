# Migrating scheduler, kid-admin and fitness

## Outcome

The three domains run as [apps](../architecture/apps.md), with the behaviour and message formats recorded under [`legacy/`](../../legacy/README.md), as Notes from Triggers with autonomy held per gate. `legacy/` and the Google Drive state are gone.

## Order

| Order | Domain | Why here | What it proves |
|---|---|---|---|
| 1 | Scheduler | Simplest, used daily, and the others hand it dates | A calendar Source and Tool, scheduled Triggers, a gate, app State |
| 2 | Kid-admin | Adds untrusted mail and the first domain request | The trust check, Knowledge, one app asking another |
| 3 | Fitness | Independent apart from scheduling; non-Google credentials | A Source and Tool server with its credential held by Core |

## Mapping

Rules, preferences and templates become the app's Skills; facts about the world become Knowledge; whatever runs wrote becomes State, imported once from Drive with [`drive_client.py`](../../legacy/drive_client.py). Check that every section of each `CONTEXT.md` has a destination.

| Domain | Sources and Tools | Triggers | Gates |
|---|---|---|---|
| Scheduler | Calendar Source (read) and Tool server (write), offered to other apps | Weekday and weekend morning brief with invite check, Sunday digest | Answer an invite: act and report. Add an entry: ask |
| Kid-admin | Gmail Source through a shared mail reader, untrusted below the app's threshold | Weekday brief (silent on non-school days), Sunday digest | A diary item is a domain request, *a dated commitment exists*, handled by scheduler |
| Fitness | Hevy and Garmin Sources, the sync scripts as Tool servers | Sunday review, then the week proposal | An approved session is the same domain request |

The kid-admin email-scan evals become eval cases. Fitness's plan, goals and knee-care pages become Knowledge, its training log State. A strength session recorded by both Hevy and Garmin is merged.

## Needs

Mail, calendar and account Sources, domain requests and applying a staged Deliverable ([Core](README.md#core)); Knowledge and the Ratchet ([Learning](learning.md)); off-site backup, since State then lives only in `core.db` ([Operations](operations.md)); push for a brief read on a phone ([Client](client.md)).

## Rules

- Triggers hold local time, so a clock change needs no edit.
- A Tool server's error says whether it is the credential (401) or its scope (403).
- Parity for each app means: the same items found, in the same format, at the same time. Compare against the recorded formats before relying on it.

## Open decisions

- Whether the unofficial Hevy and Garmin APIs stay. Proposed: yes, each behind its Tool server.

## Done when

- The briefs, digests, invite asks and the fitness review arrive as Notes with the recorded content and formats.
- A school diary date and an approved training session are each added to the calendar once.
- The Drive state is in the apps' tables and a restore recovers it.
- Each app has eval cases for its formats and gates.
- `legacy/` is deleted.
