# Route

Every instruction travels one route, whoever issues it. Adapters at the edge (the Client API for HTTPS, the broker for MCP, the model gateway for model calls, the Scheduler for time) translate an instruction into a Request and nothing more.

## One log

History is a single append-only log of Facts in `core.db`; every entry records something that happened. A Request is a kind of Fact.

A Request carries its type, principal, the app and Task it acts for, the gate it names (if any), its source trust (for a Request from a Session, the lowest trust level that Session has read), a payload and a correlation id. **A requester never asserts its gate**: Core derives it before Policy decides (from the pull request's files for a merge, from the manifest for a Step's acceptance), and a Request type's own rule sets it otherwise. The Route appends the Request, obtains Policy's decision once, records that as a Fact and acts on it:

- *allow*: dispatches it to its handlers and returns the reply. Tool and model calls reply synchronously; a domain request replies at once with the child Task ids, and their results arrive as Task state.
- *deny*: raises the refusal to the caller.
- *ask*: holds it. Only reactions ([trust](sources-trust.md#reactions)) and changes behind a gate ([work](work-sessions.md#gates)) are ever held; Tool and model calls are allowed or denied.

Other Facts record what happened as a result (`TaskCompleted`, `NoteAnswered`, `ToolCalled`, `RequestHeld`). The State tables are **projections**: each Fact's projector updates them in the same transaction as the append, and nothing else writes them, so a crash never separates a Fact from its effect. They are not rebuilt from the log, so History stays a record and is never the home of anything that must be remembered.

Subscribers (Ledger, Ratchet, Monitoring, Notifier, the Task engine, and the Scheduler for event Triggers) follow the log and are woken after each commit. One that writes to `core.db` keeps a cursor, advanced in the same transaction, so it processes each Fact exactly once; the Notifier may at worst send a duplicate push. A subscriber that raises stops at that Fact, without skipping or retrying, and is reported.

## Held Requests

When Policy says *ask*, the Route records the hold and replies *held* at once; no caller waits. The Task the Request acts for becomes Blocked on the owner, and the Step whose result it carries is held at its gate: this is what approval is. A Request held for trust blocks neither, since its Session is still running.

The **leading app's Manager role** raises the Note: for work published as a domain request, the publishing app; otherwise the app whose Policy asked. The Note's responses are owner Requests to approve or decline; the Route dispatches the held Request on approval or records the decline, and the Task engine moves the Task on. A response may carry another owner Request only if its type is on the Inbox's allow-list, checked when the Note is raised and again when it is answered. One approval covers what it holds: an approved change is not asked about again when it is applied. For a pull request, that is the exact commit the owner saw, or that commit with its base branch merged in by Core, once its checks pass.

## Handlers

Each Request type states how many handlers it takes: exactly one for an instruction with a known owner (call a Tool, raise a Note, create a Task, apply a Deliverable), or one or more for a domain request. A handler is a Core component, a Tool (served by Core or by an app's Tool server, through the broker), or an app task type, for which the Task engine creates a child Task. Tests check that every Request type has its handlers and that every declared handler names a real type. A Request whose handlers are all Paused fails loudly.

## Domain requests across apps

A domain request names a need in its own domain's terms (*a dated commitment exists*, not *create a calendar event*), so the publishing app knows the shared vocabulary ([`apps/shared/`](../../apps/shared/README.md)) and nothing about who answers. The Task engine creates one child Task in each app that declares a handler for it; the publishing Task is Blocked on its children, so gathering their answers is ordinary Task state. Each child stages its own Deliverables, and each part reaches the owner as it is ready.

## What stays direct

Not an instruction, so not a Request: Core reading its own Stores; app code reading app data; pure functions the Route uses, such as Policy's decision; the stream of an Attended Session to the PWA (steering it is a Request); and code within one component.

## Rules

- Facts are notifications, not workflow: multi-step work is Task state, never a chain of messages.
- Every message is a typed model in the monorepo, named in the past tense: a Request for what was asked, a domain request for the need it names, any other Fact for what happened.
- Sessions never touch the log; they reach the route only through the broker. The tool list the broker offers a Session is a convenience; the Route's decision is authoritative.
- Large payloads are artifacts that messages reference.
- No external message broker; one would earn its place only if Core spanned more than one process or machine.

## Principals and the Manager role

Every Request carries one principal, and Policy decides by principal.

A Manager is a role, not a process type. It does not sequence Steps: Core runs the Steps and gates a manifest declares for a task type, and the Manager only judges what a finished Step's outcome leads to (go on, redo a Step, or something that is not a Step, such as a merge request) and supplies the next Step's input. For most apps the judgement part of the role is held by an agent Session, started by the app's Triggers on the Facts a Manager judges: a Task finishing, blocking or going quiet; a Note answered; a periodic plan review. Parts that need no judgement are fixed code: raising the Note for a held Request and, for the platform app, the liveness delivery, Notes asking for lapsing authorisations, and Notes for Monitoring's threshold breaches.

**Agents do not escalate; Managers do.** An agent that cannot continue without something ("which Friday run, 6am or 7pm?") ends its Session saying what it needs, as part of its outcome. The Manager answers from what it knows, or sets the Task Blocked on the owner and raises the Note. The answer makes the Task Ready, and a new Session picks it up with the answer in its context.

**Tasks for the owner.** When a Task performed by the owner is created, and again as its date approaches if it is not done, the app's Manager raises a Note asking for it; marking it done completes the Task. A platform View lists every open owner Task across apps.

The platform app's agent Manager is the front door: an owner-raised Note not addressed to an app starts a Session there, which answers it, publishes a domain request, or creates Tasks.
