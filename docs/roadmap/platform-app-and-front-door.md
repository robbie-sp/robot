# Platform app and front door

## Outcome

Anything the owner raises that is not addressed to a particular app is understood, not just forwarded. Today the noticeboard app (`apps/noticeboard/`) sends every such Note to Development by a `NoteForwardRequested` Request and does no work of its own (§7, §24). When this project is done, the **platform app**'s agent Manager role holds a Session for each such Note. It answers the owner, publishes a domain request to the app that should act, or creates Tasks across several apps, and it says what it did in a new Note (§12: each Note stands alone). Items no app claimed are triaged instead of vanishing. The platform Manager role also raises Notes for Monitoring's threshold breaches and for the Learnings app's findings, and its liveness delivery does not depend on any agent. The owner has decided, from evidence, how a matter that spans apps reaches them: as one Note or as several.

## Scope

**In** (platform architecture §7, §12, §15, §16, §20, §23, §24; specification Managers and "Work that spans two apps is owned by both"):
- **The platform app.** An app at `apps/platform/` with its manifest, Policy, a `front_door: true` marker and capabilities. The noticeboard's forwarding behaviour moves into it as its fixed-code part, and `apps/noticeboard/` is retired at cut-over.
- **Routing owner-raised Notes.** An agent Manager role: a Trigger on an owner-raised Note not addressed to an app starts a Session that answers, publishes a domain request, or creates Tasks. When it needs the owner it ends saying what it needs, and the Manager sets the Task Blocked on the owner and raises the Note (§7). A Skill for the work, and a route directory the Session reads: each app's subject, task types and domain-request vocabulary.
- **Monitoring and Learnings Note raising.** The table from Facts (threshold breaches, Learnings findings such as Knowledge proposals and repeating issues) to the Note's kind, wording and deduplication, held by the platform Manager role. Fixed code where no judgement is needed.
- **Liveness stays fixed.** A test that the liveness Note is delivered with the agent Manager disabled or failing (Invariant 6).
- **Triage of unclaimed items.** A platform-app Trigger on unclaimed `ItemArrived` Facts (the §20 seam) starts a triage Session that ignores, raises an Info Note, or proposes a new app or claim. The Session is bounded by the item's trust level.
- **Arbitration.** The platform Manager's part where two apps cannot agree on work that spans them, escalating to the owner where neither should decide alone (specification).
- **One matter, several Notes.** A decision record on whether and how to gather the parts of cross-app work into one Note (§23, §20), and the chosen change if the owner picks one.
- **Platform Views.** The owner-Tasks View across apps (§7) and a front-door activity View (what was routed where), as A2UI documents.
- **Evals.** Routing cases built from real owner Notes, and Monitoring-Note fixtures.

**Out** (with the project that owns each item):
- The measure framework, thresholds, the Facts for breaches, the fixed-code Note for a breach and the liveness delivery itself, and the dead-man's switch: Operations. This project builds the agent half and the mapping on top, and must not make those depend on it.
- The Learnings app, Knowledge, Evals machinery and the Ratchet: Knowledge, Evals, Ratchet and Learnings. This project consumes their Facts.
- Triggers held as data, Sources, the reader contract and trust assignment, the capability broker: Core completion. The unclaimed-item Fact may need a small Core change, listed in Task 9.
- The A2UI renderer, the Inbox and the Note renderer: the Client UI briefs.
- Each domain's own Manager and its use of routed requests: Migrating existing robot domains.
- Gathering every part of cross-app work into one Note by default, if the owner chooses not to (§20), and one lead per item when several apps react to it (§20, claims).

## Depends on

- **Core completion**, for Triggers held as data (its Task 8: front-door and triage Triggers should be rows, not code), and the reader contract and trust assignment (its Task 10) for triage. The capability broker and trust tracking (its Tasks 2–3) are needed before triage reads untrusted content with Tools. The manifest-driven Steps (its Task 7) are used by the front-door Task type.
- **Standards and Skills foundation**, for the Skill layout and the platform-tier vocabulary rules the routing Skill follows.
- **Development app**, for the domain-request vocabulary shared in `apps/shared/` (its Task 14, needed by Task 2 here) and the Task creation path that routed work uses, and for the Project-level review that Task 13 there may share with this project.
- **Operations** (its Tasks 1–2 and 9), for the platform Manager role's fixed-code part, the measure Facts and the liveness delivery. This project's Task 1 creates `apps/platform/` first, and Operations' Task 2 builds on it (see Risks).
- **Knowledge, Evals, Ratchet and Learnings**, for the eval format (Task 6 here) and for the Learnings Facts (Task 5 here).

## Can run in parallel with

- **Client UI: PWA, A2UI Views and Linux desktop and Android**, throughout. The platform Views here (Task 11) follow the renderer; nothing else waits.
- **Operations**, once `apps/platform/` exists. Task 1 here should be scheduled with or before its Task 2; after that they touch different files.
- **Knowledge, Evals, Ratchet and Learnings**, apart from Tasks 5 and 6 here.
- **Development app and Core completion**, as long as this project's Tasks 3, 4 and 7 wait for Core's Triggers as data.
- **Task 10 (the decision record)** can start any time as a document, though its evidence comes from running Task 7 for a while.

## Proposed Tasks

Each one pull request, in order. All touch `apps/` and some `platform/`; `platform/` changes are always-ask merges (Invariant 2).

1. **Platform app shell.** Create `apps/platform/` with a manifest (`front_door: true`, Policy, capabilities) and move the noticeboard's forwarding into its fixed-code Manager part, behaviour unchanged. `apps/noticeboard/` stays until Task 5. First, because Operations and every later Task need the app to exist; it is a refactor with no change the owner sees.
2. **Route directory.** A named read query that returns each app's subject, task types, domain-request vocabulary and whether it accepts owner requests, derived from manifests. Needs Task 1. The Session reads this to choose; no routing table is kept anywhere else.
3. **Front-door Skill and task type.** The routing Skill (`apps/platform/skills/`), the manifest's `front-door` task type with its Policy: it may read the directory, publish domain requests and create Tasks, and raise nothing. Includes the outcome shape: answered, routed (to which app) or needs the owner. Needs Tasks 1–2 and Standards.
4. **Agent Manager for owner-raised Notes.** A Trigger (as data) on an owner-raised Note not addressed to an app starts the Session; the Manager reads its outcome and acts: publish the request or create the Tasks, raise the follow-up Note, or set the Task Blocked on the owner. Behind a setting that selects the agent or the fixed forwarder. Needs Tasks 1–3 and Triggers as data (built).
5. **Notes for Monitoring and Learnings.** The table from Facts to Note kind, wording and deduplication for breaches and Learnings findings, as fixed code in the platform Manager role, with a quiet-hours and merge-while-open rule for repeats. Needs Operations' Tasks 1–2 and the Learnings app's Facts. Independent of Tasks 3 and 4.
6. **Eval cases for routing and Notes.** Fixtures from real owner Notes (including ambiguous ones and ones that should be answered without routing) and from Monitoring and Learnings Facts; the cases name the Skill and the gate they cover. Needs the eval format from Knowledge, Evals, Ratchet and Learnings and Tasks 3 and 5. Before Task 7 (cut-over).
7. **Cut-over.** The agent becomes the default after Task 6's eval pass and a trial period set by the owner; the forwarder remains as a fallback when the agent fails or the Session limit is reached. Remove `apps/noticeboard/` and the §24 front-door item. After Tasks 4 and 6, because it removes the working path.
8. **Liveness independence test.** A test, in `platform/check`, that the liveness Note and Monitoring Notes are raised with the agent Manager disabled and with its Session failing. Needs Operations' Task 9 and Task 4. Small, and kept separate so it stays after any later refactor.
9. **Unclaimed-item triage.** Core emits an unclaimed `ItemArrived` Fact when no app's filter matched (if it does not already); a Trigger starts a triage Session with the item's trust level and only read Tools; outcomes are ignore, Info Note or proposal. Needs the capability broker and trust tracking (built), and Task 4. Last of the agent work, because it handles untrusted content and needs the broker's trust handling.
10. **Cross-app work: arbitration and the one-matter decision.** A decision record, with the owner: leave as separate Notes; have the leading app raise one Note that the publishing Task completes when its children finish (the §20 seam); or have the platform Manager raise a gathering Note. The change is built only if the owner picks one. Includes the arbitration path. Needs Task 4 and evidence from real use across at least two apps, so it follows Migrating existing robot domains' first domains.
11. **Platform Views.** The owner-Tasks View across apps and the front-door activity View, as A2UI documents over named read queries, with snapshot tests. Needs Task 4 and the PWA's renderer.

## Done when

- A Note the owner raises that is not addressed to an app produces a Session in the platform app. The owner sees a reply or a Note saying where it went, and a Task or domain request exists in the receiving app, shown in the Task list.
- An ambiguous Note produces a Blocked Task on the owner and a Note carrying the question, and the answer reaches the new Session's context.
- With the agent disabled the owner's Note still reaches Development through the fixed forwarder; with it stopped, the liveness Note and a Monitoring Note still arrive.
- A Monitoring threshold breach and a Learnings finding each raise one Note, and a repeat while it is open does not raise another.
- An item no app claims leads to a triage outcome recorded as a Fact, and an Unknown-trust item cannot cause an action beyond its Tools' scope.
- The routing eval cases pass and are part of the check.
- The owner's decision on one matter versus several Notes is recorded, and the §23 question is answered or deferred with evidence.
- `apps/noticeboard/` is gone, and the §24 items on the fixed-code front door can be deleted; the owner-Tasks View lists open Tasks across at least two apps.

## Risks and open questions

- **Who creates `apps/platform/`.** Decided in the [roadmap overview](README.md): Task 1 here lands first, early in phase 1, as a refactor; Operations' Task 2 builds on it. If Operations is somehow first, Task 1 becomes a rename and the manifest additions.
- **A new failure point for the owner's Notes.** An agent that mis-routes, or fails, leaves the owner's Note unanswered. Mitigation: the fixed forwarder as fallback until Task 7, and a Note raised when a front-door Session fails, so a Note is never silently dropped.
- **Mis-routing and action beyond the owner's intent.** A routed domain request is subject to its own app's Policy and gates, so the front door cannot do more than the owner could ask for. The Skill should prefer asking over guessing; the eval cases measure this.
- **Shared Manager role.** The same role holds fixed code (Operations, Task 5 here) and an agent part; [Operations](operations.md) states the split from its side. Keep them as separate declarations in the manifest so changes to the agent part cannot affect liveness; changing the Manager declaration is always-ask (§7).
- **Triage reads untrusted content.** Unknown-trust items can carry injection. The Session has only read Tools and no gate that sends, and relies on Core's trust tracking; triage waits for it. Open: whether the §20 tightening (content forwarded by a Trusted person treated as Unknown) is wanted first.
- **One matter, several Notes** (§23). The owner has not chosen. Task 10 waits for evidence because tuning follows observation (specification: absorption deferred). The risk is Task 10 never getting evidence if few cross-app Tasks exist; if so, defer it and say so.
- **Invariant 2's reach.** The platform app lives under `apps/`, where only manifests are pinned (platform architecture §11), but the Core changes in Tasks 4 and 9 are. Narrowing the pin (§23) would speed this project but is not made here.
- **Cost of a Session per Note.** Every owner Note starts one. The concurrency limit (Core completion, Task 9) must give owner-initiated work priority, or the front door queues behind Development Steps.
