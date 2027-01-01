# Platform architecture

How the platform of the [specification](../specification.md) is built: what runs where, each component's responsibility, how instructions travel and how the invariants are enforced. It is the target. Where the code falls short, the [roadmap](../roadmap/README.md) says so, and nowhere else does. How the built parts work and why is in the READMEs beside the code ([platform](../../platform/README.md), [apps](../../apps/README.md), [deploy](../../deploy/README.md)).

| Page | Covers |
|---|---|
| This page | Summary, principles, decisions, terms, components, invariants |
| [Route](route.md) | Requests, Facts, held Requests, domain requests, principals and the Manager role |
| [Sources and trust](sources-trust.md) | How outside material arrives and what it may cause |
| [Work and Sessions](work-sessions.md) | Triggers, Tasks, gates, Projects, Policy, Sessions |
| [Apps](apps.md) | The app package, plugging in, changing an app, learning |
| [Client](client.md) | Notes, Views, the web app, auth, notifications, the desktop design |
| [Operations](operations.md) | Stores, monitoring, deploy, recovery |

Nothing here is permanent: challenge any decision with a better one.

## Summary

One Python service, **Core**, runs on the owner's Linux machine (rob-mini) and is the platform. It holds the Inbox, Policy, Registry and Ledger, runs Triggers, Tasks and Sessions, reads every outside channel, measures everything through Monitoring, and owns the Stores.

Every instruction, from the owner, an agent, an app, a Trigger or Core itself, travels **one route**: a typed Request, recorded as a Fact on a single append-only log, decided once by Policy and dispatched to its declared handlers. Policy's decision and everything that happens as a result are Facts on the same log, which is History; the State tables are projections of it.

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

## Engineering principles

These govern the code as much as the architecture. Code follows Development's [`code-standards`](../../apps/development/skills/code-standards/SKILL.md) Skill; these add what is particular to the platform.

1. **Failures are Facts.** A failure is recorded as a Fact and handled by the declared rule for that kind of work; Monitoring makes it visible. If Core crashes, systemd restarts it.
2. **Typed contracts in one repo.** Contracts are typed (Pydantic models, generated TypeScript types), everything lives in one repo, and tests catch a contract change, so nothing inside the system guards against bad data.
3. **Handlers append, subscribers react.** Handlers append Facts; components that record, measure or react subscribe to them.
4. **Single owner; outages are acceptable.** Nothing is built for scale, high availability or zero-downtime deployment. A mechanism earns a place only by honouring a specification principle or invariant.

## Decisions at a glance

| Decision | Choice |
|---|---|
| Host | rob-mini (Linux), Core as a systemd service. No other execution host |
| Backend | Python: strict type checking, Pydantic for contracts, `uv` for environments |
| Instructions | One route: typed Requests, themselves Facts on one append-only log, decided once by Policy, dispatched to declared handlers; the log is History and State tables are projections of it |
| Agent execution | pi in RPC mode, one rootless container per Session; agents read and stage, never act |
| Acting on the world | Only by applying a staged Deliverable at its gate, under the owning app's Policy |
| Outside material | Read once per channel by Sources; every item carries its originator's trust level |
| Apps | Packages in the monorepo; Tool servers and code Tasks run as processes; a Manager is a role |
| Client | One TypeScript PWA served by Core, installed on every device |
| Network and auth | Tailscale only; Core never internet-exposed; WebAuthn for user presence on grants of access |
| Push | Web Push (VAPID), payload end-to-end encrypted |
| Views and Note bodies | A2UI 1.0 Views bound to named queries; Notes are markdown plus typed responses |
| Stores | SQLite files through SQLAlchemy, Alembic migrations; Knowledge in a separate private git repo of markdown |
| Repos | Monorepo for platform and apps; separate Knowledge repo |
| Deploy | Pull, sync, migrate, restart; rollback by previous commit and pre-migration copy |
| Learning | An ordinary Learnings app, fed by Facts |

## Terms

The [specification](../specification.md)'s vocabulary is used throughout. These mechanism terms belong to the architecture only.

| Term | Meaning |
|---|---|
| **Request** | An instruction on the route: a Fact recording that a principal asked for something to be done (distinct from the specification's "at the owner's request", which is a kind of Trigger) |
| **Fact** | An entry on the log recording that something happened: a Request, Policy's decision on it, or a handler's result |
| **Route** | The single path every Request travels |
| **Adapter** | Translates an outside form (HTTPS, MCP, a model call, a clock tick) into Requests; holds no logic |
| **Handler** | What carries out a Request and appends its result Facts: a Core component, a Tool, or an app task type |
| **Principal** | Who a Request is made by: the owner, an app's Manager role, a work Session, a code Task, a Tool server, or a Core component |
| **Domain request** | A Request an app publishes naming a need in its own terms, answered by every app that declares it handles that need |
| **Gate** | [Capabilities](../specification.md#capabilities); the unit autonomy is held in, per app |
| **Reader** | Code that sweeps one channel for new items, run by Sources |
| **Code Task** | An internal job carried out by a Python function in an app package, with no agent: a sweep for things coming due, housekeeping |
| **Staged Deliverable** | A Step's result held at a gate: a Deliverable prepared but not yet applied, such as a pull request not yet merged |
| **Artifact** | A stored file (a transcript, a staged Deliverable) that messages reference |

## Components

Each component has one responsibility.

| Component | Responsibility |
|---|---|
| **Route** | Appends each Request to the log, obtains and records Policy's decision, dispatches to the Request type's declared handlers, holds Requests Policy says to ask about, and returns replies to the caller |
| **Client API** | Adapter for the owner: serves the PWA, turns HTTPS commands into Requests from the owner principal, reads the Stores directly for the Inbox and Views, and pushes relevant Facts over WebSocket |
| **Inbox** | Handles Note Requests: raise, answer, thread |
| **Policy** | Holds Policy (autonomy per app and gate, capability scope, trust settings) and handles Requests to change it; its decision is a pure function of the principal, the app acted for, the target app, the Request type, the gate it names (if any) and the source trust, returning *allow*, *ask* or *deny*. Capability scope is the fixed part: rules over who may make each Request. Autonomy applies only when the Request names a gate |
| **Ratchet** | Subscribes to outcome Facts; submits Requests to promote or demote a gate's autonomy |
| **Registry** | Apps and their lifecycle state, declared capabilities, declared Health definitions, and channels |
| **Ledger** | Records cost from usage and Tool-call Facts |
| **History** | The log: append, the projectors that keep State tables in step with it, and cursor reads for subscribers |
| **Scheduler** | Holds Triggers; when one fires, submits a Request to create a Task or start a Step; applies each Trigger's missed-fire rule |
| **Task engine** | Handles Task Requests: Task and Project state, blocking reasons, dates, performer and failure rules; requests Sessions and code runs for Ready Tasks; turns domain requests into child Tasks and gathers them; submits the Request to apply a staged Deliverable when it may be applied |
| **Session runner** | Runs agent Sessions in containers and code Tasks as processes, within the concurrency limit; starts and restarts app Tool servers; assembles each Session's context; streams Attended Sessions to the PWA |
| **Knowledge** | Handles Knowledge-change Requests (commits with provenance), maintains the search index, and provides scoped read-only mounts to the Session runner |
| **Sources** | Runs each channel's reader when a sweep is due or asked for; assigns each new item's trust level and records it |
| **Capability broker** | All MCP traffic: adapter for Sessions (one endpoint each; every call becomes a Request) and handler for Tool calls (forwarding to the Tool's server with the credential it needs); tracks the lowest trust level each Session has read |
| **Model gateway** | Adapter and handler for model calls: forwards to the provider with the key added and streams the reply back; records usage as a Fact |
| **Monitoring** | Measurement: computes health, activity, cost, quality and learning-loop measures; records threshold breaches as Facts |
| **Notifier** | Delivers "a Note needs you" to devices: WebSocket to open clients, Web Push to the rest |

The eval runner is not a component: running a verification set is a Task whose Sessions the Session runner starts against recorded fixtures.

## How the invariants are enforced

The [invariants](../specification.md#invariants) and what holds each.

| Invariant | Mechanism |
|---|---|
| 1. Only Managers (and the owner) place Notes | Policy's capability scope denies raising a Note to any principal but the owner or a Manager role; a work Session is neither |
| 2. Platform changes never ratchet | Merging to `platform/` is a gate pinned at always-ask, as are manifest changes ([Changing an app](apps.md#changing-an-app)); the Ratchet never evaluates them; app code cannot read Core's database or secrets |
| 3. No gate rises above the floor without a verification set | The Ratchet never promotes a gate no eval case covers |
| 4. Taking in and acting are separate | Policy's capability scope denies agents every change to the world; acting is applying a staged Deliverable at its gate. Trust is assigned by Sources, never by readers or agents, and set only by the owner; a reaction to material below the app's threshold is held for the owner |
| 5. Apps change one another's data only through offered capability | Changes travel the route to the owning app's handler. For tables a write guard enforces it: SQLite's authorizer refuses a write to an app's tables unless a projector of that app makes it, and refuses a projector that writes any other table or appends a Fact. App code outside projectors is covered by review |
| 6. A liveness delivery | Fixed-code platform Manager, backed by a dead-man's switch that also stops when the pipeline is stuck ([Out of band](operations.md#out-of-band)) |
