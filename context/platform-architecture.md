# Platform Architecture

> **Scope.** How the platform defined in [`specification.md`](specification.md) is built, at the highest level: what runs where, the major components and their single responsibilities, how the invariants are enforced, and how the system is deployed. It uses the specification's vocabulary and does not redefine it — read that first. It says nothing about delivery order or implementation steps; §20 lists what is left to planning.
>
> `robot/ARCHITECTURE.md` describes the system running today, which this platform replaces and is not constrained by.
>
> **Nothing here is permanent.** A later session is welcome to challenge any decision with a better one.

---

## 1. Summary

One Python service, **Core**, runs on the owner's Linux machine (rob-mini) and *is* the platform. It holds the Inbox, Policy, Registry and Ledger, runs Triggers, Tasks, Managers and Sessions, measures everything through Monitoring, and owns the Stores.

Agent work runs in a **container per Session**, driven by **pi** over its RPC protocol. A container has no network: its only ways out are Core's **capability broker** (Tools, over MCP) and Core's **model gateway** (model calls). That is what makes Policy and the invariants enforceable rather than trusted.

Every instruction — from the owner, an agent, an app, a Trigger or Core itself — travels **one route**: a typed Request on a durable log, checked once by Policy and dispatched to its declared handlers. What happens as a result is recorded as Facts on the same log, which is History.

**Apps** are packages in the monorepo — a manifest that is the app contract, plus Skills, Manager instructions, View definitions, eval cases and, where needed, Python code for Tool servers and code Tasks.

The owner uses **one web app (PWA) served by Core**, installed on Linux, Windows, macOS and Android, reached over a private **Tailscale** network, with **Web Push** for notifications. There are no native shells, no app stores and no developer accounts.

```
   owner's devices (tailnet): installed PWA on desktop and Android
                     │ HTTPS + WebSocket (tailscale serve)        ▲ Web Push
┌─────────────────── rob-mini ───────────────────────────────────┼──────────┐
│  ┌──────────────────────── CORE (Python, systemd) ─────────────┴───────┐  │
│  │ Client API · Inbox · Policy · Registry · Ledger · History           │  │
│  │ Scheduler · Task engine · Session runner · Monitoring · Notifier    │  │
│  │ Route · Capability broker (MCP) · Model gateway                     │  │
│  └──────▲─────────────────────▲──────────────────────────▲─────────────┘  │
│         │ MCP                 │ model calls              │ RPC (stdio)    │
│  ┌──────┴─────────────────────┴──────────────────────────┴───────┐        │
│  │ Session containers: pi + workspace + read-only Knowledge      │        │
│  └───────────────────────────────────────────────────────────────┘        │
│  App Tool servers (MCP subprocesses)    SQLite files · Knowledge repo     │
└───────────────────────────────────────────────────────────────────────────┘
   outbound only: model providers · external services (via Tools) ·
   push services · off-site backup · dead-man's switch
```

---

## 2. Engineering principles

These govern the code as much as the architecture.

1. **Fail loudly and simply.** Errors propagate; they are not wrapped, translated or retried by default. A failed Session fails its Task with the traceback in History, and Monitoring makes it visible. If Core crashes, systemd restarts it.
2. **Do not over-guard.** No defensive handling of `None` or malformed data inside the system. Contracts are typed (Pydantic models, generated TypeScript types), everything lives in one repo, and tests catch a contract change. Bad data raises.
3. **Few documents.** The specification and this document explain what code cannot. Everything else is code with plain docstrings.
4. **Single responsibility, at every level.** Components, modules, classes and functions each do one thing. Components emit facts; those that record, measure or react subscribe, rather than every component calling History, Ledger and metrics itself (§4.1).
5. **Single owner; outages are acceptable.** Nothing is built for scale, high availability or zero-downtime deployment. A mechanism earns a place only by honouring a specification principle or invariant; anything else is deferred (§19).

---

## 3. Decisions at a glance

| Decision | Choice |
|---|---|
| Host | rob-mini (Linux), Core as a systemd service. No other execution host |
| Backend | Python: strict type checking, Pydantic for contracts, `uv` for environments |
| Client | One TypeScript PWA served by Core, installed on every device |
| Network | Tailscale only; Core is never internet-exposed; inputs from the world are pulled by Tools |
| Device auth | Tailscale identity; WebAuthn for user presence on Authorise answers |
| Push | Web Push (VAPID), payload end-to-end encrypted |
| Agent execution | pi in RPC mode, one rootless container per Session |
| Apps | Packages in the monorepo; Tools as MCP subprocesses; a Manager is a role |
| Views | A2UI 1.0, bound to app-declared named queries |
| Note bodies | Markdown plus typed accepted responses; optionally an A2UI surface |
| Internal communication | One route: every instruction is a Request on a durable log in `core.db`, checked once by Policy and dispatched to declared handlers; outcomes are Facts; the log is History |
| Operational stores | SQLite files, plain SQL, forward-only migrations |
| Knowledge | Separate private git repo of markdown; Core the only committer |
| Repos | Monorepo for platform and apps; separate Knowledge repo |
| Deploy | Pull, sync, migrate, restart; rollback by previous commit and pre-migration snapshot |
| Learning | An ordinary Learnings app, fed by Facts through its Triggers |

---

## 4. Core components

Each component has one responsibility.

| Component | Responsibility |
|---|---|
| **Route** | The one path for every instruction: appends each Request to the log, obtains Policy's decision, dispatches to the request type's declared handlers, and returns replies to the waiting caller (§4.1) |
| **Client API** | Adapter for the owner: serves the PWA, turns HTTPS commands into Requests from the owner principal (Tailscale identity), reads Stores directly for the Inbox and Views, and pushes a projection of Facts over WebSocket |
| **Inbox** | Handles Note requests: raise, answer, thread |
| **Policy** | A pure decision invoked by the Route: given principal, request type, task type and taint, returns *allow*, *ask* or *deny*; holds autonomy levels and runs the ratchet on recorded outcomes |
| **Registry** | Apps, their lifecycle state and versions, the capabilities each offers and consumes, health |
| **Ledger** | Records cost from usage and Tool-call Facts |
| **History** | The log: the append-only record of every Request and Fact, which subscribers read (§4.1) |
| **Scheduler** | Holds Triggers; when one fires, submits a Request (normally to create a Task); applies each Trigger's missed-fire rule |
| **Task engine** | Handles Task requests: Task and Project state, blocking reasons, dates and performer; turns a request handled by apps into child Tasks and gathers them; decides when a staged Deliverable is applied and submits the request to apply it |
| **Session runner** | Starts, streams, steers and stops containers running pi; assembles each Session's context |
| **Capability broker** | All MCP traffic: adapter for Sessions and code Tasks (one endpoint each, listing what Policy allows, every call becoming a Request), and handler for Tool calls (forwarding to the owning Tool server with credentials added) |
| **Model gateway** | Adapter and handler for model calls: each is a Request, forwarded to the provider with the key added and streamed back; usage recorded as a Fact |
| **Monitoring** | Measurement (§13): computes health, activity, quality and learning-loop measures; flags threshold breaches |
| **Notifier** | Delivers "a Note needs you" to devices: WebSocket to open clients, Web Push to the rest |

The eval runner is not a component: running a verification set is a Task whose Sessions the Session runner starts against recorded fixtures.

### 4.1 The route

Every instruction in the system travels one route, whoever issues it: the owner, an agent, an app, a Trigger or a Core component. Adapters at the edge — the Client API for HTTPS, the broker for MCP, the model gateway for model calls, the Scheduler for time — only translate an instruction into a typed message with its principal; they hold no logic.

Two kinds of message share one append-only log in `core.db`, and that log is History:

- **Request** — asks for something. It carries its type, principal, payload and a correlation id. The Route appends it, obtains Policy's decision once (*allow*; *deny*, raised to the caller; or *ask*, which holds the request until the owner answers), dispatches it to the handlers its type declares, and resolves the waiting caller with the reply — streamed, for model calls. A handler that raises produces a failure Fact and the error is raised to the caller.
- **Fact** — something happened (`TaskCompleted`, `NoteAnswered`, `ToolCalled`, `DeliverableApplied`). A handler appends a Fact **in the same transaction** as the state change that caused it, so a crash never separates the two. Subscribers — Ledger, Monitoring, Notifier, the Scheduler for event Triggers — are async tasks holding a cursor, woken after each commit and catching up from their cursor at startup. A subscriber that writes to `core.db` advances its cursor in the same transaction as its writes, so it processes each Fact exactly once; the Notifier, whose effects are outside, may at worst send a duplicate push. A subscriber that raises stops at that Fact, without skipping or retrying; Monitoring reports it, and a restart resumes from the cursor.

**Handlers are declared.** Each Request type states how many handlers it takes: **exactly one** for instructions with a known owner (call a Tool, raise a Note, create a Task, apply a Deliverable, call a model), or **one or more** for domain requests that apps publish without knowing who answers — for example *a dated commitment exists*. Tests check that every Request type has its handlers and that every declared handler names a real type. At runtime, a Request whose handlers are all Paused fails loudly.

**Requests across apps.** A domain request names a need in its own domain's terms, not a handler's operation, so the publishing app knows the shared vocabulary but nothing about the apps that answer. The Task engine turns it into one child Task in each app that declares a handler for it; the publishing Task is Blocked on its children, so gathering their answers is ordinary Task state. Each child stages its own Deliverable, and the publishing app's Manager raises one Note for the whole matter (§7).

**What stays direct**, because it is not an instruction: Core reading its own Stores (serving the Inbox and Views, computing measures) — such reads change nothing and are not governed, whereas a read *by an agent* is a Tool call and travels the route; pure functions the Route itself uses, such as Policy's decision; and code within one component.

Rules that keep the route legible:

- Facts are notifications, not workflow: multi-step work is Task state, never a chain of messages.
- Every message is a typed model in the monorepo. Instructions are named as actions, domain requests as needs, Facts in the past tense. The vocabulary of domain requests lives in `apps/shared/`.
- Sessions, code Tasks and Tool servers never touch the log: they reach the route only through the broker. Policy decides which domain requests an app may publish and handle and which Facts its Triggers may subscribe to (Invariant 5).
- Large payloads — Tool results, transcripts — are stored as artifacts that messages reference.
- No external message broker; one would earn its place only if Core spanned more than one process or machine.

---

## 5. Principals and the Manager role

Every Request carries one principal: the **owner** (a device on the tailnet), the **Manager role** of an app, a **work Session**, a **code Task**, an app's **Tool server**, or a **Core component**. Policy decides by principal.

A Manager is a role, not a process type. For most apps the role is held by an agent Session, started by the app's own Triggers on the events a Manager judges — a Task finishing, blocking or going quiet; a Note answered; a periodic plan review. For the **platform app**, parts of the role are held by fixed code: the liveness delivery, Authorise Notes for lapsing Tool authorisations, and Notes for Monitoring's threshold breaches. Invariant 1 holds because Policy, on the route, denies a request to raise a Note from any principal but the Manager role, whoever holds it.

The platform app's agent Manager is the front door: an owner-raised Note not addressed to an app starts a Session there, which answers it, publishes a domain request, calls a Tool another app offers, or decomposes it into several of these.

---

## 6. Capabilities and enforcement

**Broker.** Each Session gets one MCP endpoint listing exactly the Tools and domain requests Policy allows its app and task type, for reading or changing as permitted; every call becomes a Request on the route. When the route dispatches a Tool call, the broker forwards it to the owning Tool server with credentials added; credentials live only in Core. Apps reach one another only through the route — by publishing domain requests other apps declare they handle, or by calling Tools other apps offer (Invariant 5). Each app's State is a separate database file that only its own Tool servers and code Tasks open.

**Taint, static per task type.** Every task type declares whether it **ingests** material from outside the owner's control and whether it **acts** on the world, and every Tool is labelled the same way. Policy denies acting Tools to ingesting task types unless Policy explicitly allows that class to do both (Invariant 4). Taint propagates: a Deliverable descended from ingested material — directly, or through Tasks and requests derived from it — is **never applied without the owner's answer**; Policy returns *ask* for its application whatever the class's autonomy. Work derived from outside material may still be done and staged freely; it cannot reach the world unanswered.

**Model gateway.** pi is configured with Core as its model provider. The gateway adds the real key and records usage, so keys never enter a container and the Ledger is exact regardless of harness.

---

## 7. Work

**Triggers.** Schedule, event and on-request Triggers are held in the operational store and rebuilt at startup; event Triggers fire from the Scheduler's subscription to the log, and a firing Trigger submits a Request (§4.1). Because rob-mini can be down, each Trigger declares a missed-fire rule; the default is to run once on recovery.

**Tasks.** A Task is performed by the owner, by an **agent** (through one or more Sessions), or by **code** — a Python function in the app package, run in a container like a Session but without a model, for work that needs no judgement (sweeps, checks, syncs).

**Deliverables: Sessions produce, the owning app applies.** A Session stages its Deliverable — a pull request, a change set to records, a draft message, a document, a data change, proposals. When it may be applied, the Task engine submits a request to apply it, handled by the capability of the app that owns that change, under that app's Policy:

| Autonomy | What happens to a staged Deliverable |
|---|---|
| Always ask | The Manager raises a Decide or Review Note; applied only on approval |
| Propose then act | The plan is approved before work proceeds; resulting Deliverables then apply without further asks (reading open in the specification) |
| Act and report | Applied; the Manager raises an Info Note |
| Act silently | Applied; recorded in History only |

Proposals and findings become Tasks or Notes only through the Manager.

**Work spanning apps.** When a domain request is answered by several apps (§4.1), each part is applied under the Policy of the app that owns it — each app answers for its own part. The publishing app leads: its Manager raises one Note for the whole matter, asking about the parts that need the owner and reporting the parts that do not. The owner may answer the whole or part by part.

**Projects.** A Project is a goal and its evolving set of Tasks, held by the Task engine. Its last activity is a Monitoring measure; a silent Project reaches the owner as a Decide Note (continue or abandon) through the owning app's Manager. Knowledge scoped to a Project, or to the subject it acts on, lives under that scope in the Knowledge repo (§12).

**Policy and the ratchet.** Autonomy levels live in the operational store. Every applied or declined Deliverable records an outcome against its class; Policy promotes after a run of sound outcomes and demotes on a bad one, and records both. No class rises above the floor without a verification set (Invariant 3). Platform change is never evaluated for promotion (Invariant 2).

---

## 8. Sessions

Every agent Session runs in its own **rootless container** (Podman) holding:

- the Task's **workspace** (for software work, a fresh clone of the target repository);
- the in-scope parts of the **Knowledge repo**, mounted read-only — scope is enforced by what is mounted;
- **pi** in RPC mode, driven by the Session runner over stdio;
- network limited to the broker and the model gateway. Development task types may add access to package registries; nothing else does.

pi's own shell and file tools are therefore confined to the workspace. Core's pi integration is one module with a narrow surface; another harness would be a sibling module, not a framework.

**Modes.** *Unattended* Sessions report to their Task and Manager. *Attended* Sessions stream to the PWA, where the owner can steer. *Open* Sessions are started by the owner with no Task and end in a **mandatory capture step**: a new Project or Task, a Knowledge change, a Policy change, or explicitly nothing. Captured changes follow their normal review path.

---

## 9. Apps

An app is a directory `apps/<name>/` in the monorepo:

| Contract field | In the package |
|---|---|
| Subject, Triggers, Task types, Policy defaults, Capabilities consumed and offered, Health | `manifest` — typed, validated at startup |
| Data | State schema and migrations; **named read queries** over it |
| Views | A2UI definitions that reference named queries |
| Knowledge | Scope declaration; content in the Knowledge repo |
| Manager | Manager instructions (markdown) |
| Skills | `SKILL.md` files (front-matter plus markdown) |
| Evals | Eval cases with recorded fixtures |
| Code | Tool servers (MCP, Python) and code-Task functions, where needed |

Platform-tier Skills live in `apps/shared/`. The platform app lives in `platform/` with Core.

**Lifecycle** is Registry data: Live, Paused, Retired. Paused stops an app's Triggers and Sessions immediately. Autonomy is a separate dimension, held by Policy.

**Changing an app** is a pull request. Core runs the app's evals on the branch, and may merge it itself if Policy for that app's change class allows — except that the following are always-ask, whoever proposes them:

- anything under `platform/` (stricter than the specification's governing parts alone, for simplicity);
- any change to a manifest's Policy defaults or consumed capabilities, so an app can never raise its own autonomy or reach.

Policy defaults seed Policy only when an app is first installed.

---

## 10. Views and Notes

**Note bodies** are markdown plus the Note's typed accepted responses (approve, decline, choose, free text, open thread). A Note that needs richer content carries an A2UI surface.

**Views** are **A2UI 1.0** documents, rendered in the PWA by the official React renderer against a platform catalog of components. A View's data comes from the app's named read queries, so a View is data, not code: it can be authored by an agent, reviewed as a diff, and snapshot-tested. Adding a component to the platform catalog is a platform change.

---

## 11. Client

**One PWA.** The Inbox, the Session console and app Views are a TypeScript web app served by Core and installed from the browser on each device (Chrome or Edge on desktop; Chrome on Android, which installs it as a home-screen app). It updates whenever Core deploys. Any browser on the tailnet works as a fallback.

**Protocol.** HTTPS for commands, each becoming a Request on the route, and for reads served directly from the Stores; one WebSocket carrying a projection of Facts. Pydantic models in Core are the single source of truth; TypeScript types are generated from them, and a mismatch fails the build. On reconnect the client re-fetches; while offline it shows its last Inbox read-only.

**Auth.** Core listens behind `tailscale serve`, which provides HTTPS and the caller's tailnet identity; only the owner's devices are on the tailnet. Answers to Authorise Notes additionally require WebAuthn user presence (fingerprint or device PIN). OAuth consent for Tools is carried by Authorise Notes, with the redirect returning to Core over the tailnet.

**Notifications.** The Notifier sends Web Push with the Note's kind and summary in an end-to-end-encrypted payload, so the notification shows even if the tailnet is not connected; answering needs it. Quick responses are action buttons on the notification. Free-text responses open the app — the main limitation of a PWA against a native app (§19).

---

## 12. Stores

| Store | Medium |
|---|---|
| **Operational** — Inbox, Tasks, Projects, Triggers, Policy, Registry, Ledger, Session metadata | `core.db` (SQLite) |
| **History** | The log of Requests and Facts (§4.1): an append-only table in `core.db` — in the same file as the state it records, so both commit together; update and delete rejected by the database; readable by Sessions through a Tool labelled *ingests* |
| **State** — each app's operational state and durable domain data | `state/<app>.db` (SQLite), one file per app, schema and migrations in the app package |
| **Knowledge** | Separate private git repo of markdown |
| **Evals** | Cases in the monorepo with their app; results in `core.db` |
| **Artifacts** — transcripts, attachments, staged Deliverables | Filesystem |
| **Secrets** | A file readable only by Core's system user; included in backups only encrypted |

**Migrations.** Numbered plain-SQL files, applied in order at startup, tracked with SQLite's `user_version`. Forward-only: a database file is copied before migrating, and rollback restores that copy. Database access is plain SQL, no ORM.

**Knowledge.** Markdown pages, organised by scope (platform, app, project, subject) and cross-linked in the manner of an LLM-maintained wiki. Front-matter carries scope, provenance (the Sessions and Notes it came from), when it was last confirmed, and status: **active** or **archived**, with a reason. Proposals the owner declines are recorded as **declined** so they are not proposed again. A Knowledge change is an ordinary Deliverable (a document change): reviewed in the Inbox, committed by Core with its provenance. A full-text index is derived from the repo for retrieval. Kept separate from the monorepo because it is personal data that changes constantly and should not trigger tests or deploys.

**Backup.** SQLite files and artifacts are backed up off-site continuously or nightly; both repos are pushed to private remotes.

---

## 13. Monitoring

Monitoring is a component with one responsibility: **measurement**. It subscribes to Facts and reads the Stores to compute:

- **health** — Triggers firing, Tools usable, Tool authorisations nearing expiry, apps failing, event-log subscribers stuck or lagging;
- **activity** — Sessions run, Notes raised, answered and ignored, messages sent, warnings and failures;
- **cost** — spend by app, class of work and model;
- **learning loop** — verification-set size and pass rate per app, Knowledge proposals accepted and declined, Knowledge past its freshness;
- **quality** — first-time approval rate, owner corrections and declines, edits made to Deliverables before approval.

It does not raise Notes itself. Threshold breaches go to the platform app's Manager role, which raises them (Invariant 1). Its measures are browsable as a platform-app View; nothing relies on the owner looking (Principle 4).

---

## 14. Learning

Learning is not Core machinery. Core records the signals as Facts — Session ended, Task failed, Deliverable declined or corrected, Note ignored, eval results — and a **Learnings app** consumes them through ordinary Triggers. It proposes Knowledge corrections, Skill changes and new eval cases, and finds issues that repeat across Sessions. Its proposals reach the owner through its Manager and land only through review. How often it runs is that app's design.

The owner's half of Principle 1 is the capture step at the end of every Open Session (§8).

---

## 15. Network and security

- Core listens only on the tailnet, via `tailscale serve`. Nothing is exposed to the internet.
- Inputs from the world are pulled by Tools labelled *ingests* (polling mail, calendars, APIs).
- Credentials exist only in Core's secrets file and are used only by the broker and the model gateway.
- Agent-written code — Sessions, Tool servers, code Tasks — never runs inside Core's process.

---

## 16. Repos, deploy and backup

**Monorepo**: `platform/` (Core, PWA, the platform app, platform evals) and `apps/` (one directory per app, plus `apps/shared/`). One test suite covers every contract. The change class of a pull request follows from the paths it touches (§9).

**Knowledge repo**: separate and private (§12).

**Deploy.** When `main` has a new commit with passing tests, a systemd timer on rob-mini runs the deploy script: pull, `uv sync`, copy the databases, migrate, restart Core. If Core fails to come up, the owner rolls back by checking out the previous commit and restoring the copied databases — by hand or with `doctor`. Invariant 2 is satisfied at merge, where the owner reviews every platform change; deploying is mechanical.

---

## 17. Out of band

Diagnosing a failed platform is out of band (specification §12). The architecture provides three things for it:

- **Liveness delivery** — a daily Info Note at a fixed time, raised by fixed code in the platform app's Manager role (Invariant 6).
- **Dead-man's switch** — Core pings an external check-in service on a schedule; if the pings stop, that service alerts the owner by email. This turns the liveness delivery's absence into something the owner is told, rather than something he must notice.
- **`doctor`** — a command-line tool on rob-mini that works when Core does not: status of Core, Stores, containers and tailnet; rollback; restoring a backup.

---

## 18. How the invariants are enforced

| Invariant | Mechanism |
|---|---|
| 1. Only Managers place Notes | Policy, on the route, denies raising a Note to any principal but the Manager role (§5) |
| 2. Platform changes never ratchet | Paths under `platform/` are always-ask; Policy never evaluates platform change for promotion; apps cannot change their own Policy defaults or consumed capabilities without the owner (§9) |
| 3. Nothing rises above the floor without a verification set | Policy refuses promotion for an app without one (§7) |
| 4. Taking in and acting are separate | Task types and Tools declare *ingests*/*acts*; Policy on the route denies the combination, and holds for the owner the application of anything descended from ingested material (§6) |
| 5. Apps interact only through offered capability | The route is the only path between apps — published domain requests to declared handlers, and offered Tools; each app's State is a separate file only it opens (§6) |
| 6. A liveness delivery | Fixed-code platform Manager, backed by the dead-man's switch (§17) |

---

## 19. Deferred, with the seam that keeps them cheap

Not built now; each can be added without reshaping anything above.

| Deferred | Seam |
|---|---|
| Model tiers per task type, per-Session cost ceilings | Model gateway |
| A second harness | Sibling to the pi module |
| Egress proxy with per-class allowlists | Container network profiles |
| Webhook ingress (e.g. Tailscale Funnel) | A new adapter on the route, its Requests labelled *ingests* |
| MCP Apps for Views the catalog cannot express | A2UI catalog and a sandboxed frame in the PWA |
| Search/describe/call bridge for large Tool catalogs | Broker |
| Automated restore drills | A platform Trigger and a Monitoring measure |
| Offline answering with queued responses | Client protocol |
| A native Android shell (inline text replies, widgets) | The PWA is served by Core; a shell would wrap it unchanged |

---

## 20. Left to planning

Libraries (web framework, async runtime, SQLite access, Web Push, WebAuthn), the PWA's framework around the A2UI React renderer, container image contents, the manifest and protocol schemas, the platform A2UI catalog's first components, eval fixture format, backup and dead-man's-switch services, and all questions of delivery order and migration from the current system.

---

## 21. Influences

OpenClaw and Hermes Agent, two open-source personal-agent platforms, were studied. Taken from them: a single long-lived daemon with a typed client protocol; in-process messaging with durable state in SQLite and no external broker — but one route for every instruction, where OpenClaw grew three overlapping hook systems; taint after reading outside material; one durable scheduler that coalesces missed runs; a `doctor` tool; A2UI for agent-authored UI; a learning loop that archives rather than deletes — here put behind review, with provenance; and the `SKILL.md` format. Not taken: in-process, unsandboxed plugins, chat channels as the owner's surface, and unreviewed memory writes.

---

## 22. Open questions

- **PWA limits.** Free-text answers open the app rather than replying inline from the notification; desktop notifications need the browser running in the background; Firefox on desktop cannot install the PWA.
- **Concurrency.** How many Sessions rob-mini runs at once, and how the Scheduler prioritises when saturated.
- **Young dependencies.** pi (0.x) sits behind one module and A2UI (just reached 1.0) behind the renderer; churn is contained but real.
- **Shared capability.** Platform-tier Skills in `apps/shared/` ratchet like app changes; the specification's open question on a stricter bar applies.
- Specification open questions that the architecture inherits: the meaning of *propose then act*, and the ratchet's signal for silent work.
