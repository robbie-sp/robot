# Migrating existing robot domains

## Outcome

Scheduler, kid-admin and fitness run as apps under the specification's app contract, and the Claude Code Routines, the orchestrator, the messenger poll and the Google Drive state files are gone. Each domain keeps the behaviour and message formats it has today. The owner now meets them as Notes in the client, with Autonomy on each action held by Policy, and the Ratchet and Learnings working on them like any other app. `robot/ARCHITECTURE.md` is replaced by a pointer to the platform documents.

The move also ends a problem that the old design could not fix. `robot/ARCHITECTURE.md` records five failed attempts to give Routine subagents their Calendar and Gmail Tools. Under the platform a Session gets its Tools from the capability broker, so the direct-call fallback and its workarounds are not carried across.

## Scope

**In:**
- An inventory and mapping record, a parity checklist per domain, and the shared domain-request vocabulary the domains need (*a dated commitment exists*, *a week of sessions is proposed*).
- A one-off migration harness: read-only import of Drive state into app State, and a shadow-run mode.
- Three apps in `apps/`: `scheduler`, `kid-admin`, `fitness`, each with manifest, Triggers, Policy defaults, Skills, State, Knowledge scope, Sources and Tool servers as the mapping below shows.
- The pilot, scheduler, then kid-admin, then fitness, each with a shadow run, a named parity check, a rollback, and a cut-over that disables its Routine entries.
- Retiring the orchestrator, the messenger poll and `r-messenger`. Routing becomes the platform app's job and owner conversation becomes Notes.
- Replacing `*-memory.md` and `memory-consolidate` with Learnings, `robot-log` with the Ledger and Facts, and the warning digest with Monitoring.
- Decommission: Routines, `.claude/agents/`, domain `CONTEXT.md` folders, the `robot/` files and Drive state use.

**Out:** (with the project that owns each item)
- Skill layout, manifest conventions and the Standards Skills the ported Skills use: Standards and Skills foundation.
- Isolated Sessions: [Session isolation](session-isolation.md).
- The capability broker, the reader contract, trust assignment, the shared email reader, Triggers as data and per-app state files: Core completion. This brief writes the domain readers and Tool servers on top.
- Knowledge repo, scoped search, Evals, the Ratchet and the Learnings app: Knowledge, Evals, Ratchet and Learnings. This brief supplies the content and the cases from the domains.
- Platform app shell, route directory and front-door Skill: Platform app and front door.
- Notes, Web Push, WebAuthn, A2UI Views and the Android client: Client UI briefs.
- Monitoring, Ledger, backup, deploy and `doctor`: Operations.
- Redesigning any domain's behaviour. Improvements come after cut-over, through Learnings and Development.
- New domains (the specification names none here).

## Depends on

- **Standards and Skills foundation**, for the Skill layout and the Step Skills that the ported Skills sit beside (its Tasks 4, 9).
- **Core completion**:
  - Task 8 (Triggers as data), because the morning brief, Sunday digest and weekly review are Triggers.
  - Tasks 10–12 (reader contract, reaction check, shared email reader), for the Sources and untrusted-content handling.
  - Tasks 2 and 3 (broker, trust tracking), since a Session reads email and writes calendar entries only through broker Tools.
  - Task 14 (per-app state files), because each app's State is `state/<app>.db`.
- **Knowledge, Evals, Ratchet and Learnings**: Tasks 8–10 (Knowledge repo, commits, scoped search) before kid-admin and fitness context moves. Tasks 1, 5 and 6 (fixtures, Ratchet, Session cases) before any gate is allowed to rise above the floor. Task 13 (Learnings skeleton) before Task 10 below.
- **Platform app and front door**: Tasks 1–3 and 7 (shell, route directory, front-door Skill, cut-over) before Task 9 below retires the orchestrator.
- **Operations**: Tasks 1–2 (Monitoring and its Notes) before the warning digest goes; Task 4 (Ledger by app) before `robot-log` goes; Tasks 7–8 (off-site backup and restore) before any domain goes live, because State will then exist only in `state/<app>.db`.
- **Client UI (PWA, Views, Linux)**: Notes with typed responses and approvals exist today and are enough for the pilot. Web Push (its Task 6) is needed before cut-over of the morning brief, because the owner reads it on a phone.
- **Development app**, for the `apps/shared/` vocabulary file (its Task 14) before Task 1 adds entries, and for changes to the apps after cut-over, through the normal Policy for changing an app.

## Can run in parallel with

- **Design and inventory (Task 1 below)** can begin now. It touches no code and needs no other project.
- **The harness (Task 2)** can run alongside Core completion Lanes A to D, because it only reads Drive and writes through the State API.
- **Domain Tasks** wait for their dependencies, then run by domain: scheduler first, then kid-admin and fitness. Fitness has no dependency on kid-admin, so with the pilot cut over the two can run as separate lanes. Kid-admin's diary hand-off (Task 6) needs the scheduler app, which fixes that order.
- **Client UI: Android**, which this brief does not wait for. The owner may decide otherwise (see risks).
- **Retire, memory and decommission (Tasks 9–11)** wait for all three domains.

## Recommended order, and why

| Order | Domain | Why here | What it proves |
|---|---|---|---|
| 1 (pilot) | Scheduler | The simplest and most visible: one Google connector, four Skills, daily value, and every other domain hands dates to it. | The whole contract end to end: a Calendar Source and Tool server, scheduled Triggers, a gate with Autonomy (*act and report* for invites, *propose* for events), app State, Notes replacing messenger sends, and shadow-run parity. |
| 2 | Kid-admin | Adds untrusted Gmail content, and the first cross-app domain request, which needs the scheduler app to exist. | Trust handling at the reaction (Core Tasks 11–12), Knowledge-backed context and a domain request between apps. |
| 3 | Fitness | Independent of the others except for scheduling, and it needs credentialed non-Google Sources and Tool servers, which are the least certain in Core. | A Source and Tool server that is not Google, with the credential held by Core, and a second domain request to scheduler. |
| After | Robot-level pieces | The orchestrator, messenger, memory and log serve all three, so they go only when none depends on them. | Replacing them leaves nothing the Routines still use. |

## Mapping to the app contract

Behaviour is ported as it is. `CONTEXT.md` splits by kind: preferences, rules and templates become the app's Skills; facts and context become Knowledge; durable facts under `## Learned` become Knowledge pages through the Knowledge change path; everything the runs wrote becomes State. The tables below are what Task 1 firms up.

### Scheduler

| Today | Becomes |
|---|---|
| `scheduler-morning-brief` Skill; weekday 06:30 and weekend 07:30 UTC Routine | Skill in `apps/scheduler/skills/`; schedule Trigger on weekdays and weekends, with its time in local time (this ends the BST/GMT hand edit) |
| `scheduler-invite-check` | Skill and Trigger (runs with the brief); *act and report* gate for accept or decline, which is how it behaves today |
| `scheduler-weekly-digest`; Sunday 13:00 UTC | Skill and Sunday Trigger |
| `scheduler-handle-request` (the "add this event" path) | Skill on the `owner-request` task type; the gate on adding an entry defaults to *propose* |
| `.claude/agents/r-scheduler.md` | Gone. The manifest's task types and Skills do its job. |
| Google Calendar MCP connector (primary calendar) | Calendar Source (read) and a Tool server (write), as the app's offered capability; credential held by Core |
| `scheduler-state.json` (invite tracking, pending decisions) | App State tables in `state/scheduler.db`, imported once |
| Format sections of `scheduler/CONTEXT.md` (brief, digest, invite check) | Skill text with the format as an eval fixture; preferences become Knowledge |
| 401 versus 403 guidance | Tool server errors that say which, kept as a Skill rule |

### Kid-admin

| Today | Becomes |
|---|---|
| `kid-admin-email-scan` Skill and its `evals/evals.json` | Skill in `apps/kid-admin/skills/`; the evals move into the app's eval cases |
| `kid-admin-daily-brief`, `kid-admin-weekly-digest`, `kid-admin-handle-request` | Skills; weekday daily-brief Trigger (it still stays silent on non-school days) and Sunday digest Trigger |
| Gmail MCP connector (read-only) | Gmail Source through the shared email reader. Its content is untrusted below the app's threshold, so the reaction check applies. |
| `kid-admin-state.json` (dedup, `flagged_diary_ids`) | State in `state/kid-admin.db` |
| Kids, schools, clubs, scope and noise-cutting rules in `kid-admin/CONTEXT.md` | Knowledge scope for `kid-admin` (facts) and Skill text (classification rules) |
| `[DIARY: …]` trailer and orchestrator hand-off | A domain request *a dated commitment exists* published by kid-admin and handled by scheduler (Task 6) |

### Fitness

| Today | Becomes |
|---|---|
| `fitness-hevy-sync` + `hevy_sync.py`; `fitness-garmin-sync` + `garmin_sync.py` | Sources for Hevy and Garmin; the ported scripts become Tool servers in `apps/fitness/`; credentials held by Core and passed with the call |
| `fitness-weekly-review` (Sunday 16:30 UTC) and `fitness-propose-week` (runs after it) | Skills with a Sunday Trigger; propose-week stays a second Step of the same task type |
| `fitness-handle-request` | Skill on the `owner-request` task type |
| `fitness-log.json` and its schema in `fitness/CONTEXT.md` | State in `state/fitness.db`; schema as tables with a named read query |
| `fitness/01–06` plan, goals and knee-care documents | Knowledge pages (fitness scope); the message templates and suggestion rules stay in Skills |
| propose-week replies that need booking | A domain request *a dated commitment exists* published to scheduler, replacing the orchestrator's hand-off |

### Robot-level

| Today | Becomes |
|---|---|
| `r-orchestrator` Skill and routing table | The platform app's front-door Skill and route directory (Platform app Tasks 2–3); nothing ported |
| `r-messenger`, `messenger-state.json`, hourly poll, `robot/telegram.md` | Notes. The poll is deleted. An optional push-only route stays if the owner decides so. |
| `robot/whatsapp.md`, `robot/whatsapp-skill/`, `robot/whapi-messages-list-bug.md` | Deleted (proposed; the owner confirms) |
| `robot-log-<YYYY-MM>.jsonl`, `robot/logging.md` | Facts in History, and the Ledger by app |
| `robot/scripts/warning_digest.py`, the Sunday warning-digest check | Monitoring measures and Notes |
| `*-memory.md`, `memory-consolidate`, monthly PR, `robot/memory.md` | Learnings proposals as Knowledge changes |
| `robot/drive-state-io.md`, `drive_client.py` | Used once by the harness; then deleted |
| `.claude/hooks/session-start.sh`, `robot/scripts/requirements.txt` | Deleted when no Routine remains |
| `.claude/agents/*.md` and Routines | Deleted at decommission |

## Proposed Tasks

Each one pull request, in order. Cut-over Tasks name their parity check and rollback.

**Foundation**

1. **Inventory and mapping record.** For each domain, list its Skills, Routines, Drive files, connectors and credentials against the app contract (the tables above, made exact). Include a parity checklist for each cut-over (what "same behaviour" means: the same items found, the same format, the same time within a tolerance) and add the domain-request vocabulary entries to the `apps/shared/` file that [Development app](development-app.md) Task 14 creates. It comes first because it is a document and every later Task cites it.
2. **Migration harness.** A read-only import of Drive state into app State using `drive_client.py` as the reader, and a shadow-run mode where the new app produces its output as a Note while the Routine still sends. A command compares the two. It is not needed again after the last cut-over. It comes before the pilot because the pilot is the first user.

**Scheduler (pilot)**

3. **Scheduler app.** Manifest, Calendar Source and Tool server, the four Skills ported to `apps/scheduler/skills/`, Triggers for the morning brief, invite check and Sunday digest, gates for adding an entry and accepting or declining, State for `scheduler-state.json`, and eval cases from the format sections. Not enabled for the owner yet; it runs in shadow only.
4. **Scheduler shadow run and cut-over.** Run beside the Routine for the owner's chosen trial, compare using the parity checklist, then disable (not delete) the scheduler Routine entries. Rollback: re-enable the Routine entries; the Drive file is still current because the Routine, not the app, was the writer until the switch. Switch the writer at cut-over and make the Drive file read-only after.

**Kid-admin**

5. **Kid-admin app.** Gmail Source (read-only, untrusted) using Core's shared email reader, the email-scan Skill with its evals, daily-brief and weekly-digest Triggers, State for `kid-admin-state.json`, and the Knowledge content for kids, schools and clubs. It needs Knowledge Task 9 and Core Tasks 11–12.
6. **Diary hand-off, and kid-admin cut-over.** Replace the `[DIARY: …]` trailer with the domain request *a dated commitment exists*, handled by the scheduler app under its propose gate. Then shadow run and cut-over of kid-admin. Parity check: the same diary items are found, and none are added twice. Rollback: re-enable the Routine entries and restore the trailer-based hand-off, which stays in the orchestrator until Task 9.

**Fitness**

7. **Fitness app.** Hevy and Garmin Sources, the ported sync scripts as Tool servers with credentials held by Core, `fitness-log.json` imported into State, weekly-review and propose-week Triggers, and propose-week replies as a domain request to scheduler. Whether the unofficial APIs stay is the owner's decision (see risks).
8. **Fitness shadow run and cut-over.** The Sunday review runs beside the Routine. Parity check: the same sessions, the same totals and the same suggested focus. Rollback: re-enable the Routine entry.

**Retire the shared pieces**

9. **Retire the orchestrator and messenger.** Routing is handled by the platform app, owner replies are Notes, and the messenger polling Routine is removed. `r-messenger` and Telegram stay only as an optional push route if the owner decides so. Needs all three domains cut over and Platform app Task 7.
10. **Memory and logging.** `*-memory.md` and `memory-consolidate` are replaced by Learnings. `robot-log` is replaced by the Ledger and Facts. The warning digest is replaced by Monitoring. Each replacement is checked against what it did before; history in the old log is kept as an archived file in the Knowledge repo, not imported.
11. **Decommission.** Delete the Routines, `.claude/agents/`, the domain `CONTEXT.md` folders, the `robot/` files and Drive state use. Replace `robot/ARCHITECTURE.md` with a pointer to the platform documents, and update the `AGENTS.md` layout and README. Do this one last, after the Drive files have been backed up and held for the owner's chosen period.

## Done when

- No Routine is enabled, and `robot/ARCHITECTURE.md` is a pointer to `context/` documents.
- The morning brief, invite check and Sunday digests arrive as Notes at the usual times, from Triggers in Core, with the same content and formats as the Routine versions did.
- A new school email reaches kid-admin through its Source and raises the same brief items as before. A diary item becomes a request to scheduler that adds the entry under its gate, once.
- The Sunday fitness review and the proposed week arrive as before, and a proposed session can be booked through scheduler.
- Every Drive state file's contents are in the matching `state/<app>.db`, and a restore from backup recovers them.
- Each app has eval cases for its formats and gates, and Learnings records outcomes for them.
- A search of the repository finds no reference to the orchestrator, `r-messenger`, `drive-state-io` or the Routines except in history.
- Every Skill, Routine, Drive file and connector in the inventory is accounted for by a Task above.

## Risks and open questions

- **Waiting for the Android client.** Notes in the PWA plus Web Push may be enough for the owner. The owner decides whether cut-over waits for Android.
- **Trial length.** The owner decides how many agreeing runs make a trial and who calls the pilot cut-over. Proposed: two weeks for the scheduler, one Sunday cycle for fitness.
- **Telegram.** Keep it as a push-only fallback, or drop it? Notes plus Web Push are the owner's surface (§22), so dropping it is proposed. The owner decides in Task 9.
- **WhatsApp leftovers.** `robot/whatsapp.md`, `robot/whatsapp-skill/` and `robot/whapi-messages-list-bug.md` are inert rollbacks. Proposed: delete in Task 11.
- **Unofficial Hevy and Garmin APIs.** They may break. The owner decides whether fitness keeps them; the Tool server boundary makes a later swap local.
- **Core is not ready for Sources other than GitHub.** The Calendar and fitness Sources are the first readers after email. If the reader contract slips, scheduler can ship with a Tool-server read only, since a Calendar poll is not an inbound item. Fitness is last for this reason.
- **Time zones.** The Routines are in UTC and are changed by hand at the clock change. Triggers must hold local time, and the parity check needs to cover the changeover.
- **Dual writers.** During a shadow run both the Routine and the app might write the Drive file or the calendar. The harness only reads Drive, and the shadow app never uses the write Tool until cut-over.
- **Credentials.** Gmail, Calendar, Hevy and Garmin credentials move to Core's secrets file. The Google OAuth scope problem (a 403 on write after a reconnect) must be re-granted once for Core.
- **Untrusted mail.** Kid-admin reads Unknown senders. It cannot go live until the reaction check (Core Task 11) holds its requests.
- **Domain Sessions on the host.** Session isolation is the last project, so domain Sessions run on the host and an agent's shell is not confined to the broker. Mitigation: no domain credential is in a Session's shell or environment, because Core holds them and Tool servers use them. The owner may hold kid-admin's go-live for Session isolation instead.
- **Policy defaults.** Moving to Autonomy per gate may change what the owner is asked about. Seed *act and report* only where the owner's current rules already say so (invite responses and, for now, the diary hand-off), and *propose* otherwise.
- **Context lost in the move.** `CONTEXT.md` files hold much that the Skills rely on. Task 1's mapping must show each section's destination, and the review pass checks that none is dropped.
- **Invariant 2.** Nothing here is under `platform/`, but the manifests are always-ask for Policy and capability changes. Each app PR will need the owner's approval, so the pilot has real review time.
