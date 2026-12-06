# Core completion: sessions, sources and state

## Outcome

An agent Session starts with only its named Skills and `AGENTS.md`, and reaches Core through a capability broker that applies Policy's capability scope and records what the Session read and its lowest trust level. Material reaches robot through Sources, with trust assigned by Sources and not only by GitHub polling. Core runs the manifest's Step sequence, holds Triggers as data, gives each app its own state file, shows and creates Tasks without Projects, and schedules Sessions within a concurrency limit and a priority order.

This closes the Core shortcuts in [platform architecture §24](../../context/platform-architecture.md), except Sessions on the host and the model gateway, and answers the §23 concurrency question. The Development, Operations and Knowledge briefs name the Core Tasks they need, and this one orders them.

## Scope

**In:**
- The capability broker, trust tracking in it, and the Session profile (named Skills plus `AGENTS.md`).
- Sources: reader contract, trust assignment from Policy, `ItemArrived`, Session-started and manual sweeps. The shared email reader and the webhook adapter (Tasks 12 and 13) were not built here; the first domain that needs them builds them.
- Manifest-driven Step sequencing.
- Triggers as data.
- App table ownership: a write guard in Core's database layer.
- Tasks without Projects, shown and creatable.
- Concurrency limit and prioritisation.

**Out:**
- Step Skills: Standards and Skills foundation. Thin-prompt text and wiring: Development app (its Task 11). This brief supplies the Session profile.
- The agent Manager, the Step sequence declared by Development, and the `apps/` merge pin: Development app (its Tasks 6, 10, 11 and 12 name the Core work here; the pin is the owner's decision there).
- Monitoring Notes, the Ledger, off-site backup, deploy gating and `doctor`: Operations.
- Knowledge component and the Ratchet: Knowledge, Evals, Ratchet and Learnings. This brief provides the Session profile that carries the scope only.
- PWA, Web Push and A2UI Views: Client UI briefs. Showing Tasks without Projects in today's client is in; its redesign is theirs.
- Domain-specific readers (calendar, Garmin, Hevy, chat, school mail rules): Migrating existing robot domains. This brief delivers the reader contract and one proving reader.
- Deferred items of §20: lead app per item, a second harness.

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
9. **Concurrency and prioritisation.** The Session runner enforces a configured limit. When saturated, pending Steps start in the rule recorded in [platform architecture §9](../../context/platform-architecture.md), and the health view shows queued work. This resolved the §23 question.

**Lane C: Sources**

10. **Reader contract and trust assignment.** A reader reports items with originator and verified flag. Sources assigns trust from Policy's one list, stores the artifact and records `ItemArrived` (§8). The GitHub reader moves onto the contract with no change in behaviour. Per-app trust thresholds in Policy are added if not present.
11. **Reaction check and growing trust.** When a Session reaction is below the app's threshold, Policy answers *ask* and the Request is held with a Note offering *approve once* and *approve and trust this sender*. Depends on Tasks 3 and 10.
12. **Not built: shared email reader.** The first domain that reads mail (kid-admin, in [Migrating existing robot domains](migrating-existing-domains.md)) builds it. Proposed scope: the proving reader: fetch, verify sender (SPF, DKIM, DMARC), originator, and forwards and attachments taking trust per §8. It has a scheduled sweep, a manual sweep, and a sweep started from a Session through a broker Tool. Core holds the credentials, authorised through an Authorise Note. Depends on Task 10; the sweep Tool on Task 2.
13. **Not built: hook adapter.** An authenticated webhook endpoint (Tailscale Funnel) that starts a Sources sweep (§20 seam). It is last in the lane and optional; build it only when a domain needs it, to avoid exposing an endpoint for nothing.

**Lane D: State**

14. **App table ownership.** SQLite's authorizer refuses a write to an app's tables unless that app's projectors make it, and a projector writing any other table. State stays in `core.db`, so nothing moves and atomicity, backup and rollback are unchanged. The per-app files `state/<app>.db` were retired in review.

**Lane E: Standalone Tasks**

15. **Tasks without Projects, shown and creatable.** The client lists them. The owner can create one from the Inbox or from an Open Session's capture, through a Request to the owning app, and Core's route accepts a Task with no Project. Development's own rule that Tasks need a Project is its Task 5.

**Shortcut coverage**

| Shortcut (§24, §23) | Closed by Task |
|---|---|
| No capability broker | 2, 3 |
| Minimal profile, no skills | 1 |
| Polling; GitHub the only Source | 10 (email reader and hook adapter, 12 and 13, not built) |
| Trust (§8) enforced at the reaction | 3, 11 |
| App tables written only by their app's projectors | 14 |
| Manifest Steps checked, not driving | 7 |
| Triggers not held as data | 8 |
| Tasks may exist without a Project, not shown | 15 |
| Concurrency question (§23, answered) | 9 |

**Ordering.** Task 1 is tiny and unblocks Development; Task 7 unblocks its sequencing. Trust tracking (3) and the reader contract (10) must both exist before the reaction check (11). The guard (14) is isolated because it changes the database layer every Task uses.

## Done when

- A Session calls Tools through the broker: each call is checked against Policy's capability scope, recorded in History, and stamped with the lowest trust level the Session has read.
- A Session that reads an Unknown item and then creates a Task is held with an approve Note (proven with GitHub; the email case waits for the email reader).
- A new GitHub item reaches an `ItemArrived` Fact with the right trust, and an app Trigger on it fires from the data table.
- Core runs a manifest's declared Steps with no sequencing code in the app.
- A write to an app's tables from outside that app's projectors is refused, and backup and restore are unchanged.
- With the limit at one, two Ready Tasks run in the documented order.
- The owner creates a Task without a Project and sees it.
- The §24 items above can be deleted from platform architecture, and the §23 concurrency question is answered.

## Risks and open questions

- **Guard gap.** App code outside its projectors (a Manager, a reader) runs as Core and can write Core tables; review covers it. A write path no test exercises fails with "not authorized" on first use; a revert undoes it, since no data or schema changed.
- **Invariant 2's reach.** Almost all of this is under `platform/`, so each PR is an always-ask merge. That is correct but slows the lane; the §23 narrowing is not made here.
- **Deploy risk.** Core changes restart Core with no test gate (Operations). Task 14 was built with the owner's acceptance of that risk and no pre-flight.
- **Hook exposure.** A public endpoint is a new attack surface; Task 13 is optional until needed.
- **Which reader first.** Email is proposed because it is shared and exercises verification. The owner can swap it for the first domain to migrate.
