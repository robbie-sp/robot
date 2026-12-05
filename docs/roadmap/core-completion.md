# Core completion: sessions, sources and state

## Outcome

An agent Session starts with only its named Skills and `AGENTS.md`, and reaches Core through a capability broker that applies Policy's capability scope and records what the Session read and its lowest trust level. Material reaches robot through Sources, with trust assigned by Sources and not only by GitHub polling. Core runs the manifest's Step sequence, holds Triggers as data, gives each app its own state file, shows and creates Tasks without Projects, and schedules Sessions within a concurrency limit and a priority order.

This closes the Core shortcuts in [platform architecture §24](../../context/platform-architecture.md), except Sessions on the host and the model gateway, and answers the §23 concurrency question. Isolating Sessions and the model gateway are [Session isolation](session-isolation.md), the last project; until then Sessions run on the host and gates bind the Manager and the broker but not an agent's shell. This brief owns every change in `platform/core/` except Session isolation's. The Development, Operations and Knowledge briefs name the Core Tasks they need, and this one orders them.

## Scope

**In:**
- The capability broker, trust tracking in it, and the Session profile (named Skills plus `AGENTS.md`).
- Sources: reader contract, trust assignment from Policy, `ItemArrived`, a webhook adapter, a shared email reader, Session-started sweeps.
- Manifest-driven Step sequencing.
- Triggers as data.
- Per-app state files `state/<app>.db`.
- Tasks without Projects, shown and creatable.
- Concurrency limit and prioritisation.

**Out:**
- Isolated Sessions (§10), the model gateway, git and GitHub broker Tools, and removing the host path: [Session isolation](session-isolation.md).
- Step Skills: Standards and Skills foundation. Thin-prompt text and wiring: Development app (its Task 11). This brief supplies the Session profile.
- The agent Manager, the Step sequence declared by Development, and the `apps/` merge pin: Development app (its Tasks 6, 10, 11 and 12 name the Core work here; the pin is the owner's decision there).
- Monitoring Notes, the Ledger, off-site backup, deploy gating and `doctor`: Operations.
- Knowledge component and the Ratchet: Knowledge, Evals, Ratchet and Learnings. This brief provides the Session profile that carries the scope only.
- PWA, Web Push and A2UI Views: Client UI briefs. Showing Tasks without Projects in today's client is in; its redesign is theirs.
- Domain-specific readers (calendar, Garmin, Hevy, chat, school mail rules): Migrating existing robot domains. This brief delivers the reader contract and one proving reader.
- Deferred items of §20: lead app per item, a second harness. Those that build on isolation or the gateway: Session isolation.

## Depends on

- **Standards and Skills foundation**, for the Skill layout (its Task 4) that the Session profile loads. The profile Task can start against a stub directory.
- Nothing else.

## Can run in parallel with

- **Development app**, for everything except its **[Core]** Tasks, which wait on Tasks 1 and 7 below.
- **Operations, Knowledge/Evals and Client UI** design work.
- Inside this brief, five lanes touch mostly different modules and can be built concurrently:
  - **A. Sessions** (Tasks 1–3): session runner, broker, policy.
  - **B. Engine** (Tasks 7–9): `work/`.
  - **C. Sources** (Tasks 10–13): `sources/`.
  - **D. State** (Task 14): database layer, migrations, app packages.
  - **E. Standalone Tasks** (Task 15): `work/` and `client/`.

  Lane D touches the database layer under every other lane, so it is sequenced alone (see risks). Lanes B and E both touch `work/`, so they are ordered, not parallel.

## Proposed Tasks

Each one pull request, in order within a lane.

**Lane A: Sessions**

1. **Session profile: named Skills and `AGENTS.md`.** The Session runner starts pi with exactly the Skills the Step names (from the Standards layout) and the repository's `AGENTS.md`, nothing else from the machine. The profile must approve the project, because pi loads `.pi/settings.json` Skills only for a trusted project ([README](../../README.md#skills)). It works on the host today. It comes first because it unblocks Development's thin prompts at once.
2. **Capability broker core.** A broker process in Core serves Tools to a Session over a socket: read History, publish a domain request, create a Task, stage a Deliverable. Each call is checked against Policy's capability scope and recorded. A test Session uses it first; it is not yet mandatory.
3. **Trust tracking in the broker.** The broker records the lowest trust level among items a Session read, and stamps it on the Requests the Session publishes, creates or stages (§8). Depends on Task 2. The check against the app's threshold lands with Task 11.
4. **Moved to [Session isolation](session-isolation.md) Task 2** (model gateway). The number stays so references hold; nothing is built here.
5. **Moved to Session isolation Task 3** (isolated Session). The number stays; nothing is built here.
6. **Moved to Session isolation Task 4** (cut over and remove the host path). The number stays; nothing is built here.

**Lane B: Engine**

7. **Manifest-driven Step sequencing.** Core runs the Steps and gates the manifest declares for a task type; the app's Manager only judges what an outcome leads to (§24). Existing task types are expressed in the manifest, with Development's behaviour unchanged. Development Task 6 depends on it.
8. **Triggers held as data.** Schedule, event and on-request Triggers become rows in `core.db` with missed-fire rules, created from manifests at install and by Request, instead of being rebuilt from code at startup (§9). The agent Manager's Triggers (Development Task 10) rely on it.
9. **Concurrency and prioritisation.** The Session runner enforces a configured limit. When saturated, the Task engine orders Ready work by a documented rule (the owner decides it), and the health view shows queued work. This resolves the §23 question.

**Lane C: Sources**

10. **Reader contract and trust assignment.** A reader reports items with originator and verified flag. Sources assigns trust from Policy's one list, stores the artifact and records `ItemArrived` (§8). The GitHub reader moves onto the contract with no change in behaviour. Per-app trust thresholds in Policy are added if not present.
11. **Reaction check and growing trust.** When a Session reaction is below the app's threshold, Policy answers *ask* and the Request is held with a Note offering *approve once* and *approve and trust this sender*. Depends on Tasks 3 and 10.
12. **Shared email reader.** The proving reader: fetch, verify sender (SPF, DKIM, DMARC), originator, and forwards and attachments taking trust per §8. It has a scheduled sweep, a manual sweep, and a sweep started from a Session through a broker Tool. Core holds the credentials, authorised through an Authorise Note. Depends on Task 10; the sweep Tool on Task 2.
13. **Hook adapter.** An authenticated webhook endpoint (Tailscale Funnel) that starts a Sources sweep (§20 seam). It is last in the lane and optional; build it only when a domain needs it, to avoid exposing an endpoint for nothing.

**Lane D: State**

14. **Per-app state files.** Each app's tables and Alembic branch move to `state/<app>.db`. Existing Development and noticeboard data migrates. Backup and the pre-migration copy cover every file, and the projection from the log stays correct (§14). It needs the atomicity decision in the risks, and the Standards-gated CI so the migration is tested.

**Lane E: Standalone Tasks**

15. **Tasks without Projects, shown and creatable.** The client lists them. The owner can create one from the Inbox or from an Open Session's capture, through a Request to the owning app, and Core's route accepts a Task with no Project. Development's own rule that Tasks need a Project is its Task 5.

**Shortcut coverage**

| Shortcut (§24, §23) | Closed by Task |
|---|---|
| No capability broker | 2, 3 |
| Sessions on the host | [Session isolation](session-isolation.md) |
| Minimal profile, no skills | 1 |
| Model gateway (§10, §20) | Session isolation |
| Polling; GitHub the only Source | 10, 12, 13 |
| Trust (§8) enforced at the reaction | 3, 11 |
| App tables in `core.db` | 14 |
| Manifest Steps checked, not driving | 7 |
| Triggers not held as data | 8 |
| Tasks may exist without a Project, not shown | 15 |
| Concurrency (§23) | 9 |

**Ordering.** Task 1 is tiny and unblocks Development; Task 7 unblocks its sequencing. Trust tracking (3) and the reader contract (10) must both exist before the reaction check (11). The state move (14) is isolated because it touches every table.

## Done when

- A Session calls Tools through the broker: each call is checked against Policy's capability scope, recorded in History, and stamped with the lowest trust level the Session has read.
- A Session that reads an Unknown email and then creates a Task is held with an approve Note.
- A new email reaches an `ItemArrived` Fact with the right trust, and an app Trigger on it fires from the data table.
- Core runs a manifest's declared Steps with no sequencing code in the app.
- Each app has its own `state/<app>.db`, and backup and restore cover them.
- With the limit at one, two Ready Tasks run in the documented order.
- The owner creates a Task without a Project and sees it.
- The §24 items above, except those of Session isolation, can be deleted from platform architecture, and the §23 concurrency question is answered.

## Risks and open questions

- **Atomic commit across files.** History and projections commit together in one file (§14), and a separate file per app breaks that. Options: History and Facts stay in `core.db` and app projections rebuild from the log on mismatch, or a single transaction via `ATTACH`. Decide in Task 14 before building; the owner approves.
- **Concurrency rule.** The limit depends on rob-mini and model rate limits. The priority rule (owner-initiated first, then oldest Ready, perhaps a per-app share) is the owner's decision in Task 9.
- **Invariant 2's reach.** Almost all of this is under `platform/`, so each PR is an always-ask merge. That is correct but slows the lane; the §23 narrowing is not made here.
- **Deploy risk.** Core changes restart Core with no test gate (Operations). Task 14 especially should wait for or add a pre-flight test.
- **Hook exposure.** A public endpoint is a new attack surface; Task 13 is optional until needed.
- **Which reader first.** Email is proposed because it is shared and exercises verification. The owner can swap it for the first domain to migrate.
- **Lane contention.** Lanes D and A both touch session metadata tables. Run Task 14 when no Lane A Task is in build.
