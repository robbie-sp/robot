# Platform Architecture

> **Scope.** How the platform defined in [`specification.md`](specification.md) is built, at the highest level: what runs where, the major components and their single responsibilities, how instructions travel, how the invariants are enforced, and how the system is deployed. It uses the specification's vocabulary and does not redefine it — read that first. It says nothing about delivery order or implementation steps; §21 lists what is left to planning.
>
> `robot/ARCHITECTURE.md` describes the system running today, which this platform replaces and is not constrained by. §24 records where the Core built so far still falls short of this document.
>
> **Nothing here is permanent.** A later session is welcome to challenge any decision with a better one.

---

## 1. Summary

One Python service, **Core**, runs on the owner's Linux machine (rob-mini) and *is* the platform. It holds the Inbox, Policy, Registry and Ledger, runs Triggers, Tasks and Sessions, reads every outside channel, measures everything through Monitoring, and owns the Stores.

Every instruction — from the owner, an agent, an app, a Trigger or Core itself — travels **one route**: a typed Request, recorded as a Fact on a single append-only log, decided once by Policy and dispatched to its declared handlers. Policy's decision and everything that happens as a result are Facts on the same log, which is History; the State tables are projections of it.

Agent work runs in a **container per Session**, driven by **pi** over its RPC protocol. Agents read and prepare; they never change the world directly. A change reaches the world only when a staged Deliverable is applied, under the Policy of the app that owns it. Outside material is read once per channel by the platform, and every item carries the **trust level** of its originator, which decides whether reactions to it need the owner first.

**Apps** are packages in the monorepo: a manifest that is the app contract, Skills, Manager instructions, View definitions, eval cases and, where needed, Python code for Tool servers and code Tasks.

The owner uses **one web app (PWA) served by Core**, installed on Linux, Windows, macOS and Android, reached over a private **Tailscale** network, with **Web Push** for notifications. There are no native shells, app stores or developer accounts.

```
   owner's devices (tailnet): installed PWA on desktop and Android
                     │ HTTPS + WebSocket (tailscale serve)        ▲ Web Push
┌─────────────────── rob-mini ───────────────────────────────────┼──────────┐
│  ┌──────────────────────── CORE (Python, systemd) ─────────────┴───────┐  │
│  │ Client API · Route · Inbox · Policy · Ratchet · Registry · Ledger   │  │
│  │ History · Scheduler · Task engine · Session runner · Knowledge      │  │
│  │ Sources · Capability broker · Model gateway · Monitoring · Notifier │  │
│  └──────▲─────────────────────▲──────────────────────────▲─────────────┘  │
│         │ MCP                 │ model calls              │ RPC (stdio)    │
│  ┌──────┴─────────────────────┴──────────────────────────┴───────┐        │
│  │ Session containers: pi + workspace + read-only Knowledge      │        │
│  └───────────────────────────────────────────────────────────────┘        │
│  App Tool servers and code Tasks (processes, app user)                    │
│  SQLite files · Knowledge repo                                            │
└───────────────────────────────────────────────────────────────────────────┘
   outbound only: channels read by Sources · model providers · external
   services (via Tools) · push services · off-site backup · dead-man's switch
```

---

## 2. Engineering principles

These govern the code as much as the architecture. Code follows Development's `code-standards` Skill; these add what is particular to the platform.

1. **Failures are Facts.** A failure is recorded as a Fact and handled by the declared rule for that kind of work; Monitoring makes it visible. If Core crashes, systemd restarts it.
2. **Typed contracts in one repo.** Contracts are typed (Pydantic models, generated TypeScript types), everything lives in one repo, and tests catch a contract change, so nothing inside the system guards against bad data.
3. **Handlers append, subscribers react.** Handlers append Facts; components that record, measure or react subscribe to them.
4. **Single owner; outages are acceptable.** Nothing is built for scale, high availability or zero-downtime deployment. A mechanism earns a place only by honouring a specification principle or invariant; anything else is deferred (§20).

---

## 3. Decisions at a glance

| Decision | Choice |
|---|---|
| Host | rob-mini (Linux), Core as a systemd service. No other execution host |
| Backend | Python: strict type checking, Pydantic for contracts, `uv` for environments |
| Instructions | One route: typed Requests, themselves Facts on one append-only log, decided once by Policy, dispatched to declared handlers; decisions and outcomes are Facts; the log is History and State tables are projections of it |
| Agent execution | pi in RPC mode, one rootless container per Session; agents read and stage, never act |
| Acting on the world | Only by applying a staged Deliverable at its gate, under the owning app's Policy |
| Outside material | Read once per channel by Sources; every item carries its originator's trust level |
| Apps | Packages in the monorepo; Tool servers and code Tasks run as processes; a Manager is a role |
| Client | One TypeScript PWA served by Core, installed on every device |
| Network and auth | Tailscale only; Core never internet-exposed; WebAuthn for user presence on Authorise answers |
| Push | Web Push (VAPID), payload end-to-end encrypted |
| Views and Note bodies | A2UI 1.0 Views bound to named queries; Notes are markdown plus typed responses |
| Stores | SQLite files through SQLAlchemy, Alembic migrations; Knowledge in a separate private git repo of markdown |
| Repos | Monorepo for platform and apps; separate Knowledge repo |
| Deploy | Pull, sync, migrate, restart; rollback by previous commit and pre-migration copy |
| Learning | An ordinary Learnings app, fed by Facts |

---

## 4. Terms

The specification's vocabulary is used throughout. These mechanism terms belong to this document only.

| Term | Meaning |
|---|---|
| **Request** | An instruction on the route: a Fact recording that a principal asked for something to be done (distinct from the specification's "at the owner's request", which is a kind of Trigger) |
| **Fact** | An entry on the log recording that something happened: a Request, Policy's decision on it, or a handler's result |
| **Route** | The single path every Request travels (§6) |
| **Adapter** | Translates an outside form — HTTPS, MCP, a model call, a clock tick — into Requests; holds no logic |
| **Handler** | What carries out a Request and appends its result Facts: a Core component, a Tool, or an app task type |
| **Principal** | Who a Request is made by: the owner, an app's Manager role, a work Session, a code Task, a Tool server, or a Core component |
| **Domain request** | A Request an app publishes naming a need in its own terms, answered by every app that declares it handles that need |
| **Gate** | Specification §9; the unit autonomy is held in, per app |
| **Reader** | Code that sweeps one channel for new items, run by Sources |
| **Code Task** | An internal job carried out by a Python function in an app package, with no agent — a sweep for things coming due, housekeeping |
| **Staged Deliverable** | A Step's result held at a gate: a Deliverable prepared but not yet applied, such as a pull request not yet merged |
| **Artifact** | A stored file — an ingested item, a transcript, a staged Deliverable — that messages reference |

---

## 5. Core components

Each component has one responsibility.

| Component | Responsibility |
|---|---|
| **Route** | Appends each Request to the log, obtains and records Policy's decision, dispatches to the Request type's declared handlers, holds Requests Policy says to ask about, and returns replies to the caller (§6) |
| **Client API** | Adapter for the owner: serves the PWA, turns HTTPS commands into Requests from the owner principal, reads the Stores directly for the Inbox and Views, and pushes relevant Facts over WebSocket |
| **Inbox** | Handles Note Requests: raise, answer, thread |
| **Policy** | Holds Policy — autonomy per app and gate, capability scope, trust settings — and handles Requests to change it; its decision is a pure function: given the principal, the app acted for, the target app, the Request type, the gate it names (if any) and the source trust, returns *allow*, *ask* or *deny*. Capability scope is the fixed part: rules over who may make each Request. Autonomy applies only when the Request names a gate |
| **Ratchet** | Subscribes to outcome Facts; submits Requests to promote or demote a gate's autonomy |
| **Registry** | Apps and their lifecycle state, declared capabilities, declared Health definitions, and channels |
| **Ledger** | Records cost from usage and Tool-call Facts |
| **History** | The log: append, the projectors that keep State tables in step with it, and cursor reads for subscribers (§6) |
| **Scheduler** | Holds Triggers; when one fires, submits a Request to create a Task or start a Step; applies each Trigger's missed-fire rule |
| **Task engine** | Handles Task Requests: Task and Project state, blocking reasons, dates, performer and failure rules; requests Sessions and code runs for Ready Tasks; turns domain requests into child Tasks and gathers them; submits the Request to apply a staged Deliverable when it may be applied |
| **Session runner** | Runs agent Sessions in containers and code Tasks as processes, within the concurrency limit; starts and restarts app Tool servers; assembles each Session's context; streams Attended Sessions to the PWA |
| **Knowledge** | Handles Knowledge-change Requests (commits with provenance), maintains the search index, and provides scoped read-only mounts to the Session runner |
| **Sources** | Runs each channel's reader when a sweep is due or asked for; assigns each new item's trust level; stores it and records a Fact (§8) |
| **Capability broker** | All MCP traffic: adapter for Sessions (one endpoint each; every call becomes a Request) and handler for Tool calls (forwarding to the Tool's server with the credential it needs); tracks the lowest trust level each Session has read |
| **Model gateway** | Adapter and handler for model calls: forwards to the provider with the key added and streams the reply back; records usage as a Fact |
| **Monitoring** | Measurement (§15): computes health, activity, cost, quality and learning-loop measures; records threshold breaches as Facts |
| **Notifier** | Delivers "a Note needs you" to devices: WebSocket to open clients, Web Push to the rest |

The eval runner is not a component: running a verification set is a Task whose Sessions the Session runner starts against recorded fixtures.

---

## 6. The route

Every instruction travels one route, whoever issues it. Adapters at the edge — the Client API for HTTPS, the broker for MCP, the model gateway for model calls, the Scheduler for time — translate an instruction into a Request and nothing more.

**One log.** History is a single append-only log of Facts in `core.db`; every entry records something that happened. A Request is a kind of Fact.

- **A Request** carries its type, principal, the app and Task it acts for, the gate it names (if any), its source trust (for Requests from a Session, the lowest trust level that Session has read), a payload, and a correlation id. **A requester never asserts its gate**: Core derives it in a validator that runs before Policy decides — from the pull request's files for a merge, from the manifest for a Step's acceptance — and a Request type's own rule sets it otherwise. The Route appends it, obtains Policy's decision once — itself recorded as a Fact — and acts on it:
  - *allow* — dispatches it to its handlers and returns the reply: synchronously for Tool and model calls; at once with the child Task ids for a domain request, whose results then arrive as Task state.
  - *deny* — raises the refusal to the caller.
  - *ask* — holds it (below). Only reactions (§8) and changes behind a gate (§9) are ever held; Tool and model calls are allowed or denied.
- **Other Facts** record what happened as a result (`TaskCompleted`, `NoteAnswered`, `ToolCalled`, `RequestHeld`, `DeliverableApplied`); the Route and handlers append them. The State tables — Tasks, Notes, Projects and the rest of system State — are **projections**: each Fact's projector updates them **in the same transaction** as the append, and nothing else writes them, so a crash never separates a Fact from its effect. They are not rebuilt from the log, so History stays a record rather than the home of anything that must be remembered. Subscribers — Ledger, Ratchet, Monitoring, Notifier, the Task engine, and the Scheduler for event Triggers — are async tasks holding a cursor, woken after each commit and catching up from their cursor at startup. A subscriber that writes to `core.db` advances its cursor in the same transaction, so it processes each Fact exactly once; the Notifier may at worst send a duplicate push. A subscriber that raises stops at that Fact, without skipping or retrying; Monitoring reports it and a restart resumes from the cursor.
- **Write lock.** A path that checks State and then writes opens its transaction `immediate` (`Services.transaction(immediate=True)`, `Tool.immediate`), so the check and the write see the same State: mutating routes, Tool calls, and Session start and end do. Read-only routes and subscriber sweeps stay deferred. A path that must read GitHub first reads outside the lock and re-checks its State under it, as the Session runner does with an app's `spec` and the merge check does with the pull request.

**Held Requests.** When Policy says *ask*, the Route records `RequestHeld` and replies *held* at once; no caller waits. The Task the Request acts for becomes **Blocked on the owner**, and the Step whose result it carries is held at its gate — this is what approval is. A Request held for trust (`RequestHeld.below_trust`, §8) is the exception: it blocks neither, and Core builds its Note (`trust_note`) for the app's Manager to raise. The **leading app's Manager role** raises the Note: for work published as a domain request, the publishing app; otherwise the app whose Policy asked. Because absorption is deferred, this part of every Manager role is fixed code. The Note's accepted responses are owner Requests to approve or decline the held Request; the Route dispatches it on approval, or records the decline, and the Task engine moves the Task on. A response may itself carry an owner Request (a restart offer, say), but only a type in the Inbox's allow-list (`NOTE_CARRIED_REQUESTS`), checked when the Note is raised and again when it is answered. One approval covers what it holds: an approved change is not asked about again when it is applied.

**An approval that waits.** A pull request must hold all of its base branch to merge. When the base has moved on by the time a merge is applied, Core rebases the branch, pushes it and records `PrMergeAwaitingChecks` with the commit it pushed, instead of merging. The next merge Request for that pull request carries the owner's approval and is not held. Only Core decides this, in the merge's validator, from the log and GitHub, and overwrites anything the requester sent. The approval covers that exact commit, once it has checks and all of them have passed, at the same gate. It ends when any Step is started for the Task, whatever that Step changes, since the owner has not seen the new work or review. It is used up by that one Request, which merges only if the commit is still the branch's tip. Anything else asks the owner again. `RequestAllowed.approved_request_id` names the approved Request, so History says why nobody was asked.

**Handlers are declared.** Each Request type states how many handlers it takes: **exactly one** for instructions with a known owner (call a Tool, raise a Note, create a Task, apply a Deliverable, call a model), or **one or more** for domain requests. A handler is a Core component, a Tool (served by Core or by an app's Tool server, through the broker), or an app task type, for which the Task engine creates a child Task. Tests check that every Request type has its handlers and that every declared handler names a real type. At runtime, a Request whose handlers are all Paused fails loudly.

**Domain requests across apps.** A domain request names a need in its own domain's terms — *a dated commitment exists*, not *create a calendar event* — so the publishing app knows the shared vocabulary but nothing about who answers. The Task engine creates one child Task in each app that declares a handler for it; the publishing Task is Blocked on its children, so gathering their answers is ordinary Task state. Each child stages its own Deliverables, and each part reaches the owner as it is ready (§9).

**Core Request types**, each with its one handler:

| Request | Handler |
|---|---|
| Raise, answer or clear a Note | Inbox |
| Create, update or block a Task | Task engine |
| Stage a Deliverable | Task engine |
| Publish a domain request | Task engine (creates child Tasks) |
| Apply a staged Deliverable | The owning app's capability, through the broker |
| Approve or decline a held Request | Route |
| Call a Tool | Broker |
| Call a model | Model gateway |
| Start a sweep | Sources |
| Change Policy (autonomy, scope, trust) | Policy |
| Change Knowledge | Knowledge |

**What stays direct**, because it is not an instruction: Core reading its own Stores; app code reading app data (§11); pure functions the Route uses, such as Policy's decision; the stream of an Attended Session to the PWA (steering it is a Request); and code within one component.

Rules that keep the route legible:

- Facts are notifications, not workflow: multi-step work is Task state, never a chain of messages.
- Every message is a typed model in the monorepo, named in the past tense: a Request for what was asked, a domain request for the need it names, any other Fact for what happened. The vocabulary of domain requests lives in `apps/shared/`.
- Sessions never touch the log; they reach the route only through the broker. The tool list the broker offers a Session is a convenience; the Route's decision is authoritative.
- Large payloads are artifacts that messages reference.
- No external message broker; one would earn its place only if Core spanned more than one process or machine.

---

## 7. Principals and the Manager role

Every Request carries one principal, and Policy decides by principal (§4).

A Manager is a role, not a process type. It does not sequence Steps: Core runs the Steps and gates a manifest declares for a task type (`steps`, `gates`), going from a done Step to the next declared kind through its gate, and the Manager only judges what a finished Step's outcome leads to — go on, redo a Step, or something that is not a Step, such as a merge request — and supplies the next Step's input. For most apps the judgement part of the role is held by an agent Session, started by the app's own Triggers on the Facts a Manager judges — a Task finishing, blocking or going quiet; a Note answered; a periodic plan review. Parts that need no judgement are fixed code: raising the Note for a held Request (§6), and, for the **platform app**, the liveness delivery, Authorise Notes for lapsing authorisations, and Notes for Monitoring's threshold breaches. Policy's capability scope denies raising a Note to any principal but **the owner or a Manager role**, which is how Invariant 1 holds. An app's manifest names its Manager task types; Sessions and code running for them carry the Manager principal, and changing that declaration is always-ask.

**Agents do not escalate; Managers do.** An agent that cannot continue without something — "which Friday run, 6am or 7pm?" — ends its Session saying what it needs, as part of the Session's outcome. The Manager, woken when the Session ends, answers from what it knows or sets the Task Blocked on the owner and raises the Note. The owner's answer makes the Task Ready, and a new Session picks it up with the answer in its context.

**Tasks for the owner.** When a Task performed by the owner is created, and again as its date approaches if it is not done, the app's Manager raises a Do Note; marking it done completes the Task. A platform View lists every open owner Task across apps.

The platform app's agent Manager is the front door: an owner-raised Note not addressed to an app starts a Session there, which answers it, publishes a domain request, or creates Tasks. Until it exists the front door is the **noticeboard app** (`apps/noticeboard/`, marked `front_door` in its manifest): fixed code that forwards each such Note to the app it is configured to route to, by a `NoteForwardRequested` Request, and does no work of its own.

---

## 8. Sources and trust

**Sources.** Everything pulled from outside — mail, calendars, chats, account data such as Garmin or Hevy, web pages — arrives as material from a Source, through Core's Sources component; there is no other way in. Each channel has a **reader**, which fetches new items and reports each one's originator and whether that originator was verified. Readers for channels several apps share (email, calendar) live in the platform; a reader for a channel only one app cares about lives in that app. Sources — never the reader — assigns each item's trust level from Policy's settings, stores the item as an artifact and records an `ItemArrived` Fact.

A **sweep** of a channel starts in one of four ways: on a schedule, run by Sources inside Core with the Scheduler's missed-fire rule and creating no Tasks; on a hook, when an outside service notifies (deferred, §20); manually, when the owner asks; or from a Session, through a broker Tool — "sweep my inbox for school mail", or fetching a web page — whose results arrive as stamped items like any other. Channels are registered in the Registry; their authorisations are granted through Authorise Notes and their credentials held by Core.

**Trust levels** are those of the specification: Internal, Trusted, Unknown. An item takes the trust of whoever verifiably sent or authored it, with no exceptions:

- Each kind of channel defines how it verifies an originator — for email, sender authentication (SPF, DKIM, DMARC); for chat, the platform's verified sender. **What cannot be verified is Unknown**, whatever it claims.
- A forward or reply takes the trust of its verified sender: from a Trusted person, Trusted; from the owner, Internal.
- An attachment takes its item's trust. A link followed from an item is a new item from the web, and Unknown.
- Something in the owner's own accounts written by someone else — an invitation, a shared document — takes its author's trust.

**Two settings in Policy.** How far each originator is trusted (one list, across all apps); and, per app and where needed per task type, how much trust is needed to react without the owner. The list is a table of originators per channel; the thresholds are rows seeded from the app's manifest at install (Internal, the strictest, when it declares none), which a later install does not overwrite. Items are keyed by channel and the channel's own id, so two channels may use the same id.

**The check is made when material becomes a reaction.** When a Session publishes a domain request, creates a Task or stages a Deliverable, the Request carries the lowest trust level that Session has read — tracked by the broker, not reported by the agent. If it is below the app's threshold (the Task type's, for a Task), Policy says *ask* and the reaction is held for the owner (§6); Policy decides it after scope and the gate's autonomy, and a Request held by both is one hold. A Request with no stamp (the owner's, a Manager's, Core's, or one made with the broker off) is never held for trust. Once a reaction is allowed or approved, the work that follows from it is not marked: the apps answering a domain request act on its structured content, under their own Policy.

**Growing trust.** The Note for a Request held for trust offers *Approve once*, *Approve and trust this sender* and *Decline*. The sender is the one of the item that last lowered the Session's trust, and the trust response is offered only when it can help: the item was verified, the sender is not yet listed and the app's threshold is Trusted or lower. Trust is raised only by the owner's `OriginatorTrustRequested`, carried by that response and submitted when the owner answers, so that later items from the sender arrive Trusted; it lists the sender at Trusted only, never lowers anyone and never grants Internal, which only seeding does. Declining leaves the Session's level as it was. A trust hold leaves the Step and the Task alone: the Session is still running. The system may suggest trusting an originator; only the owner grants or withdraws trust.

**Reacting to new material.** Each app's Triggers declare which `ItemArrived` Facts interest it, by simple filters such as channel, originator or kind. Every interested app reacts independently, so an item two apps react to may produce duplicate work and two Notes; Monitoring counts such items, which is the signal to introduce a lead app (§20). An item no app is interested in is recorded and nothing more.

---

## 9. Work

**Triggers** create Tasks or start Steps. Schedule, event and on-request Triggers are held as rows in `core.db`, created from manifests at install and by Request, and fired by the Scheduler as principal `core:scheduler`; nothing is rebuilt at startup. Event Triggers fire from the Scheduler's subscription to the log, and a restart resumes from its cursor, so each matching Fact fires once. Because rob-mini can be down, each schedule Trigger declares a missed-fire rule: `run_once` (the default) fires once on recovery, `skip` records the miss and waits for the next slot. Every firing, miss and failure is a Fact.

**Tasks** are performed by the owner, by an **agent** (through one or more Sessions) or by **code**. A code Task is reviewed code that cannot be talked into anything by what it reads, so it acts directly within the Tool calls its app declares, under Policy's capability scope, without passing a gate; what it does is recorded like any other change. For a Ready Task performed by the system, the Task engine requests a Session or a code run, which the Session runner starts within the concurrency limit (`max_sessions`, default 2). Work waits as a pending Step, and one Step runs at a time per Project or Task; when more Steps could start than the limit allows, they start by the rank of their Project, then owner-initiated first (the owner created the Task), then oldest first. A Step of no ranked Project (one of a done Project, or of a Task with no Project) starts before the ranked ones, since behind them it could wait forever. Steps are chosen only once every running subscriber has handled the newest Fact, so that a slot a Project frees is not given to a lower-ranked one before the Project's next Step exists; a chosen Step is checked against the same order again when its workdir is ready. A running Session is never pre-empted, and the health view lists the queued Steps. There is no per-app share; it can be added to the one ordering function when a second busy app needs it. When the work fails, the failure is recorded and the task type's declared failure rule applies: back to Ready, Abandoned, or Blocked on the owner with a Note through the Manager.

**Agents read and stage; applying acts.** In a Session an agent may read whatever its Policy allows, publish domain requests and create Tasks, and stage Deliverables — a pull request, a change to records, a draft message, a document, a data change, proposals. It never changes the world directly: the Tool calls that change things are declared in its app's manifest, and Policy's capability scope denies them except when a staged Deliverable is applied or a code Task acts within its scope.

A staged Deliverable is a Step's result held at a gate — *merge a pull request*, *add a calendar entry*, *send a reply*. As soon as it passes its gate — allowed at once, or approved by the owner — the Task engine submits the Request to apply it, handled by the capability of the app that owns the change. **Each gate is decided at its own autonomy level for that app**, so one part may apply on its own while another waits for the owner. A gate in front of a change to the app's own plan — accepting a Task's plan, changing a Project's breakdown — is decided the same way:

| Autonomy | What happens at a gate |
|---|---|
| Always ask | Held: the leading app's Manager raises a Decide or Review Note; applied only on approval |
| Propose then act | Not offered until the specification settles its meaning |
| Act and report | Applied; the Manager raises an Info Note |
| Act silently | Applied; recorded in History only |

Something that must happen in the world before work can continue — send a message, then handle the reply — is two Tasks, not one Session. Within one Task, though, one Step may change the world and a later Step react to what comes back: push a pull request, then address the comments on it.

**Work spanning apps.** When a domain request is answered by several apps, each part is applied under the Policy of the app that owns it. The publishing app leads: its Manager raises the Notes, one for each part as that part is ready — asking about what needs the owner, reporting what does not. Gathering every part into one Note is deferred (§20). Where the apps' parts conflict, the publishing Task is Blocked on the platform app, whose Manager decides or escalates to the owner.

**Projects** are a goal and its evolving set of Tasks, held by the Task engine. The active ones are ranked 1, 2, 3 and so on across all apps, with no ties: a created or reopened Project takes the bottom rank, a done or abandoned one gives its rank up, and the owner moves one by Request. A paused Project stays active, so its Facts are still reacted to: the next Step of a Task under way is recorded and waits as pending, while the Manager leaves the next Task Ready until the `ProjectUnpaused` Fact. A Project's last activity is a Monitoring measure; a silent Project reaches the owner as a Decide Note (continue or abandon) through the owning app's Manager. Knowledge scoped to a Project, or to the subject it acts on, lives under that scope in the Knowledge repo.

**Policy and the ratchet.** Autonomy is held **per app, per gate**, in `core.db`, with the trust settings. Every change applied, corrected or declined at a gate records an outcome; the Ratchet promotes a gate after a run of sound outcomes and demotes it on a bad one. It never promotes a gate that no eval case covers (Invariant 3), and never evaluates changing the platform — merging to `platform/` is a gate pinned at always-ask (Invariant 2). The owner changes Policy through a Request — from a Note, or from an Open Session's capture; trust levels change only that way.

---

## 10. Sessions

Every agent Session runs in its own **rootless container** (Podman) holding:

- the Task's **workspace**;
- the in-scope parts of the **Knowledge repo**, mounted read-only by the Knowledge component — scope is enforced by what is mounted;
- **pi** in RPC mode, driven by the Session runner over stdio;
- network limited to the broker and the model gateway, plus what its task type adds.

pi's own shell and file tools are therefore confined to the workspace, and everything beyond it goes through the broker, which records what the Session reads and its lowest trust level. An app may name a setup command for the workspace; the Session runner runs it where pi runs, before pi starts.

**pi is a harness, nothing more.** Core drives it through its RPC mode (JSONL over stdio), not its in-process SDK, which suits a Python Core across a container boundary. Orchestration, durable state, approvals and memory belong to Core (Tasks, the route, held Requests, Knowledge), so no agent framework that brings its own is used. Every platform behaviour a Session needs — staging a Deliverable, publishing a domain request, reading History — is a Tool served through the broker, never a pi extension, so the harness stays replaceable: Core's pi integration is one module, and another harness would be a sibling module.

**Modes.** *Unattended* Sessions report to their Task. *Attended* Sessions stream to the PWA, where the owner can steer. *Open* Sessions are started by the owner with no Task and end in a **mandatory capture**: a new Project or Task, a Knowledge change, a Policy change, or explicitly nothing. Captured changes follow their normal review path.

---

## 11. Apps

An app is a directory `apps/<name>/` in the monorepo:

| Contract field | In the package |
|---|---|
| Subject, Triggers, Task types (with their Steps and failure rules), Gates, Policy defaults, Health | `manifest` — typed, validated at startup |
| Capabilities consumed and offered | `manifest` — Tools used and offered; domain requests published and handled; channels it reads |
| Manager | `manifest` names the Manager task types; Manager instructions (markdown) |
| Data | State schema and migrations; **named read queries** over it |
| Views | A2UI definitions that reference named queries |
| Knowledge | Scope declaration; content in the Knowledge repo |
| Skills | `SKILL.md` files (front-matter plus markdown) |
| Evals | Eval cases with recorded fixtures |
| Code | Tool servers (MCP, Python), readers and code-Task functions, where needed |
| Runtime | `manifest` names a `runtime` — the object through which Core reaches the app's Manager, Session preparation and outcome parsing, readers, config model, and the details it shows for Projects and Tasks |

Platform-tier Skills live in `apps/shared/`. The platform app lives in `platform/` with Core.

**Plugging in.** An app is installed by its manifest's `runtime`; Core imports nothing from an app by name, and holds no app's terms. Importing the runtime registers the app's tables and projectors, which keep them in step with the log like Core's own (§6). Each app's migrations form their own Alembic branch beside Core's. Its settings are a section of Core's config, validated by the app's config model.

**App code at runtime.** Tool servers and code Tasks run as ordinary processes under an app system user, separate from Core's. Core passes the credential a Tool call needs with the call. App code may read any app's State; it changes another app's data only through that app's offered capability. Code in Core's process is fenced: a write to an app's tables is refused unless made by that app's projectors (§19). App processes outside Core's process cannot open `core.db`, which is readable only by Core's user, so they read State through Core (the broker's Tools or the client API), and so cannot touch the platform itself. Core's database and secrets file are readable only by Core's user, so app code cannot touch the platform itself.

**Lifecycle** is Registry data: Live, Paused, Retired. Paused stops an app's Triggers, Sessions and handlers immediately. Autonomy is a separate dimension, held by Policy.

**Changing an app** is Development's work ([`development/architecture.md`](development/architecture.md)), under Policy for changing that app — except that the following are always-ask, whoever proposes them:

- anything under `platform/` (stricter than the specification's governing parts alone, for simplicity);
- any change to a manifest's Policy defaults, capabilities or Manager task types, so an app can never raise its own autonomy or reach.

Policy defaults seed Policy only when an app is first installed. An approved change to an app's capabilities updates its scope in Policy; autonomy is never re-seeded.

---

## 12. Views and Notes

**Each Note stands alone**: a one-off, answered or cleared on its own, carrying the context it needs. Related Notes are not threaded together — a run being moved may arrive as an Info Note and the calendar change as a separate Review Note; once the system has taken on a Note the owner raised, what follows arrives as new Notes.

**Note bodies** are markdown, with its diagrams and images rendered, plus the Note's typed accepted responses (approve, decline, choose, free text, open thread). A Note that needs richer content carries an A2UI surface. A Note offering a design for review shows its HTML mockups in a sandboxed frame.

**Views** are **A2UI 1.0** documents, rendered in the PWA by the official React renderer against a platform catalog of components. A View's data comes from the app's named read queries, so a View is data, not code: it can be authored by an agent, reviewed as a diff, and snapshot-tested. Adding a component to the platform catalog is a platform change.

---

## 13. Client

**One PWA.** The Inbox, the Session console and app Views are a TypeScript web app served by Core and installed from the browser on each device (Chrome or Edge on desktop; Chrome on Android, which installs it as a home-screen app). It updates whenever Core deploys. Any browser on the tailnet works as a fallback.

**Reference design.** [`design/desktop-ui.html`](../design/desktop-ui.html) is a clickable prototype of the desktop UI, using fake data. Its design notes are in [`design/desktop-ui.md`](../design/desktop-ui.md).

**Protocol.** HTTPS for commands, each becoming a Request, and for reads served directly from the Stores; one WebSocket carrying relevant Facts and Attended Session streams. Pydantic models in Core are the single source of truth; TypeScript types are generated from them, and a mismatch fails the build. On reconnect the client re-fetches; while offline it shows its last Inbox read-only.

**Auth.** Core listens only behind `tailscale serve`, which provides HTTPS and the caller's tailnet identity; only the owner's devices are on the tailnet, and nothing is exposed to the internet. Answers to Authorise Notes additionally require WebAuthn user presence (fingerprint or device PIN). OAuth consent for channels and Tools is carried by Authorise Notes, with the redirect returning to Core over the tailnet.

**Notifications.** The Notifier sends Web Push with the Note's kind and summary in an end-to-end-encrypted payload, so the notification shows even if the tailnet is not connected; answering needs it. Quick responses are action buttons on the notification; free-text responses open the app.

---

## 14. Stores

| Store | Medium |
|---|---|
| **State (system)** — Inbox, Tasks, Projects, Triggers, Policy and trust settings, Registry, Ledger, Session metadata, and the History log | `core.db` (SQLite). History is an append-only table: update and delete are rejected by the database; the other tables are projections of it, in the same file, so both commit together; Sessions read it through a Tool |
| **State (apps)** — each app's operational state and durable domain data | Tables in `core.db`, projected from the log like Core's; schema and migrations in the app package. Written only by the app's projectors, read by anyone (Invariant 5) |
| **Knowledge** | Separate private git repo of markdown |
| **Evals** | Cases in the monorepo with their app; results in `core.db` |
| **Artifacts** — ingested items, transcripts, staged Deliverables, and documents apps keep as records, such as Development's working documents | Filesystem |
| **Secrets** | A file readable only by Core's user; included in backups only encrypted |

**Migrations.** Alembic revisions — Core's and one branch per app — applied at startup after an online backup of the database file (`core.db.pre-<rev>`). Forward-only: rollback restores that copy. Database access is through SQLAlchemy.

**Knowledge.** Markdown pages, organised by scope (platform, app, project, subject) and cross-linked in the manner of an LLM-maintained wiki. Front-matter carries scope, provenance (the Sessions and Notes it came from), when it was last confirmed, and status: **active** or **archived**, with a reason. Proposals the owner declines are recorded as **declined** so they are not proposed again. A Knowledge change is an ordinary staged Deliverable, reviewed in the Inbox and committed by the Knowledge component with its provenance. It is kept apart from the monorepo because it is personal data that changes constantly and should not trigger tests or deploys.

**Backup.** SQLite files and artifacts are backed up off-site; both repos are pushed to private remotes.

---

## 15. Monitoring

Monitoring has one responsibility: **measurement**. It subscribes to Facts and reads the Stores to compute:

- **health** — each app's current health against the definition declared in its manifest; Triggers firing; channels being read; Tools usable; authorisations nearing expiry; log subscribers stuck or lagging;
- **activity** — Sessions run, Notes raised, answered and ignored, messages sent, warnings and failures, items more than one app reacted to;
- **cost** — spend by app, task type and model;
- **learning loop** — verification-set size and pass rate per app, Knowledge proposals accepted and declined, Knowledge past its freshness;
- **quality** — first-time approval rate, owner corrections and declines, edits made to Deliverables before approval.

A threshold breach is recorded as a Fact; a platform-app Trigger hands it to the platform Manager role, which raises the Note. Measures are browsable as a platform-app View; nothing relies on the owner looking (Principle 4).

---

## 16. Learning

Learning is not Core machinery. Core records the signals as Facts — Session ended, Task failed, Deliverable declined or corrected, Note ignored, eval results — and a **Learnings app** consumes them through ordinary Triggers; Policy grants it these Facts from every app. It proposes Knowledge corrections, Skill changes and new eval cases, and finds issues that repeat across Sessions. A Knowledge proposal is a staged Deliverable reviewed in the Inbox; a Skill or eval change is a pull request reviewed as a change to the app it touches. How often it runs is that app's design.

The owner's half of Principle 1 is the capture at the end of every Open Session (§10).

---

## 17. Repos and deploy

**Monorepo**: `platform/` (Core, PWA, the platform app, platform evals) and `apps/` (one directory per app, plus `apps/shared/`). One test suite covers every contract.

**Knowledge repo**: separate and private (§14).

**Deploy.** When `main` has a new commit with passing tests, a systemd timer on rob-mini runs the deploy script: pull, `uv sync`, copy the databases, migrate, restart Core. If Core fails to come up, the owner rolls back by checking out the previous commit and restoring the copied databases — by hand or with `doctor`. Invariant 2 is satisfied at merge, where the owner reviews every platform change; deploying is mechanical.

---

## 18. Out of band

Diagnosing a failed platform is out of band (specification §12). The architecture provides three things for it:

- **Liveness delivery** — a daily Info Note at a fixed time, raised by fixed code in the platform app's Manager role (Invariant 6).
- **Dead-man's switch** — Core pings an external check-in service on a schedule, **only while every log subscriber is keeping up**; if the pings stop, that service alerts the owner by email. A dead process and a stuck pipeline are both noticed without the owner having to look.
- **`doctor`** — a command-line tool on rob-mini that works when Core does not: status of Core, Stores, containers and tailnet; rollback; restoring a backup.

---

## 19. How the invariants are enforced

| Invariant | Mechanism |
|---|---|
| 1. Only Managers (and the owner) place Notes | Policy's capability scope denies raising a Note to any principal but the owner or a Manager role, recognised from the manifest's Manager task types (§7) |
| 2. Platform changes never ratchet | Merging to `platform/` is a gate pinned at always-ask, as are manifest Policy, capability and Manager changes (§11); the Ratchet never evaluates them; app code cannot read Core's database or secrets (§11) |
| 3. No gate rises above the floor without a verification set | The Ratchet never promotes a gate no eval case covers (§9) |
| 4. Taking in and acting are separate | Policy's capability scope denies agents every change to the world; acting is applying a staged Deliverable at its gate (§9). Trust is assigned by Sources, never by readers or agents, and set only by the owner; a reaction to material below the app's threshold is held for the owner (§8) |
| 5. Apps change one another's data only through offered capability | Changes travel the route to the owning app's handler; direct changes are excluded by review and tests (§11), and for tables by a write guard: SQLite's authorizer refuses a write to an app's tables unless a projector of that app makes it, and a projector writing any other table, or appending a Fact. App code outside projectors (a Manager reacting to a Fact, a reader) is covered by review only |
| 6. A liveness delivery | Fixed-code platform Manager, backed by a dead-man's switch that also stops when the pipeline is stuck (§18) |

---

## 20. Deferred, with the seam that keeps them cheap

Not built now; each can be added without reshaping anything above.

| Deferred | Seam |
|---|---|
| One lead per item when several apps react to it | Claims declared with the existing `ItemArrived` filters; Monitoring already counts multi-app reactions |
| Triage of items no app is interested in | A platform-app Trigger on unclaimed `ItemArrived` Facts |
| Possible tightening: content forwarded by a Trusted person treated as Unknown | Sources' trust assignment |
| Gathering every part of work spanning apps into one Note | The publishing Task already waits on its children |
| Linking related Notes, or richer context in a Note | Note bodies |
| Trust thresholds per gate (e.g. never send email in response to an Unknown sender) | Policy's decision already receives the gate and the source trust |
| Containers for Tool servers and code Tasks | The Session runner's container support |
| Model tiers per task type, per-Session cost ceilings | Model gateway |
| A second harness | Sibling to the pi module |
| Egress proxy with per-task-type allowlists | Container network profiles |
| Hooks that start a sweep (e.g. via Tailscale Funnel) | A new adapter that starts a Sources sweep |
| MCP Apps for Views the catalog cannot express | A2UI catalog and a sandboxed frame in the PWA |
| Search/describe/call bridge for large Tool catalogs | Broker |
| Automated restore drills | A platform Trigger and a Monitoring measure |
| Offline answering with queued responses | Client protocol |
| A native Android shell (inline text replies, widgets) | The PWA is served by Core; a shell would wrap it unchanged |

---

## 21. Left to planning

Libraries (web framework, async runtime, Web Push, WebAuthn), the PWA's framework around the A2UI React renderer, container image contents, the manifest, Request and Fact schemas, the first domain-request vocabulary and catalogue of gates, the platform A2UI catalog's first components, the Sources readers' verification details per channel, eval fixture format, backup and dead-man's-switch services, and all questions of delivery order and migration from the current system.

---

## 22. Influences

OpenClaw and Hermes Agent were studied. Taken from them: a single long-lived daemon with a typed client protocol and durable state in SQLite, marking work that has read outside material, a scheduler that coalesces missed runs, a `doctor` tool, A2UI, a learning loop that archives rather than deletes, and the `SKILL.md` format; avoided, their in-process unsandboxed plugins, overlapping hook systems, chat channels as the owner's surface, and unreviewed memory writes.

---

## 23. Open questions

- **PWA limits.** Free-text answers open the app rather than replying inline from the notification; desktop notifications need the browser running in the background; Firefox on desktop cannot install the PWA.
- **Young dependencies.** pi (0.x) sits behind one module and A2UI (just reached 1.0) behind the renderer; churn is contained but real.
- **Shared capability.** Platform-tier Skills and the domain-request vocabulary in `apps/shared/` ratchet like app changes; the specification's open question on a stricter bar applies.
- **One matter, several Notes.** The specification aims for the owner to see one matter, not two, when work spans apps; for simplicity each part currently raises its own Note (§9), and gathering them is deferred.
- **Invariant 2's reach.** Merges to anything under `platform/` are pinned (§11), wider than the specification's governing parts. Narrowing the pin to those parts would let the rest of Core ratchet, which the owner reviewing only at the Project level (Development specification §2) needs.
- **Specification questions this architecture proposes answers to:** conflicting Policy across apps (each part under its owning app's Policy, §9). Approval as a Task state is answered there (Blocked on the owner, §6). Still open there: the meaning of *propose then act*, and the ratchet's signal for silent work.

---

## 24. Current state

Core and two apps are built: `platform/`, `apps/development/`, `apps/noticeboard/` and `deploy/`. Where they and this document differ, the code describes what runs. The main shortcuts against this design:

- **Sessions on the host.** pi runs on rob-mini as the owner, in a worktree per Task, not in a container, with a minimal profile (no prompt templates; each Session names its own Skills and extensions); a capability broker exists (`core/broker/`, off by default behind `broker_enabled`): over a socket per Session it serves five Tools (read History, publish a domain request, create a Task, stage a Deliverable, sweep its app's Sources) as Requests from `session:<app>` and records each call, but it is not mandatory, tracks the lowest trust of the items it returned and stamps its Requests with it (Policy holds a Request below its app's threshold, §8, but items in a Step's input are not counted until that reading goes through the broker, so the stamp understates and the check holds too little, never too much), and the Session's shell, files and network are not confined to it. Gates therefore bind the Manager's Requests and the broker's, not an agent's shell.
- **Polling.** GitHub is the only Source, swept every 10 minutes while a pull request is open. It meets the reader contract (§8). Sweeps start three ways, all proven with GitHub: scheduled, the owner's manual "Check GitHub now" (which shows its result), and a Session's `sweep` Tool, which sweeps only its own app's readers, at most once per `session_sweep_seconds`, and returns counts and a cursor, not items. The email reader and the hook adapter are not built.
- **A localhost client.** A browser app at `localhost` with browser notifications, not a PWA over Tailscale with Web Push. It renders each app's details for a Project or Task, not A2UI Views.
- **Tasks without Projects are made by the owner.** The owner creates one from the client and sees it in the Tasks page; Development's Manager starts Steps only inside a Project, so it waits there.
- **A fixed-code front door.** The noticeboard app (§7) forwards every owner-raised Note not about a Project to Development, until the platform app's agent Manager exists.
- **`apps/` merges are not pinned.** A pull request touching only `apps/` (an app's manifest Policy, capabilities or Manager) goes through `merge_pr`; only `platform/` changes go through the pinned `merge_platform_pr`. Core derives which from the pull request's files (§6).
- **A banner, not a Monitoring Note.** A subscriber that raises stops and Core runs on; the UI shows a red banner naming it, with the option to skip the Fact it stopped on. The health view also shows sweep status, running Sessions, and a restart waiting for them to finish.
- **Deploy by restart Note.** `deploy/install.sh` installs Core; after a merge that changes Core, a Decide Note offers a restart: now, or when no Session is running. The restart pre-flights the new code against a copy of the database and resets to the previous commit if that fails; if Core then keeps failing to start, systemd runs `deploy/rollback.sh`, and Core records the rollback as a `CoreRestartFailed` once it serves again. The update and pre-flight are bounded by `update_timeout_s`. There is no timer and no test gate before deploying.
- **Development short of its architecture.** Its Steps are Project design, Project plan, Task design, Task plan, execute, validate and the Project review, with the Project design and each Task's plan kept as versioned working documents in Development, never in the target repository. Each Step's Session loads the Skills its kind names and its prompt is thin: it names the Step Skill to load first. Its Manager asks an agent `manage` Step at each fork a fixed rule cannot settle, and the owner approves its recommendation. Outcomes carry no flags, check results are not read, Tasks do not stack, and Notes render plain markdown. [`development/architecture.md`](development/architecture.md) is the target.
- **Backups are local.** A nightly timer writes `core.db` and the artifacts into a local directory (`backup_dir`, which may be a synced folder); there is no off-site copy.
- **Not yet built:** the Ratchet, Knowledge, Evals, Monitoring, the Ledger beyond per-Session cost, the liveness delivery, the dead-man's switch and `doctor`.
