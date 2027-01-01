# Work and Sessions

## Triggers

Triggers create Tasks or start Steps. Schedule, event and on-request Triggers are rows in `core.db`, created from manifests at install and by Request, and fired by the Scheduler; nothing is rebuilt at startup. Because rob-mini can be down, each schedule Trigger declares a missed-fire rule: `run_once` (the default) fires once on recovery, `skip` records the miss and waits for the next slot. Every firing, miss and failure is a Fact.

## Tasks

Tasks are performed by the owner, by an **agent** (through one or more Sessions) or by **code**. A code Task is reviewed code that cannot be talked into anything by what it reads, so it acts directly within the Tool calls its app declares, under Policy's capability scope, without passing a gate; what it does is recorded like any other change.

For a Ready Task performed by the system, the Task engine requests a Session or a code run, which the Session runner starts within the concurrency limit. One Step runs at a time per Project or Task; when more could start than the limit allows, Project rank decides ([start order](../../platform/core/work/sessions/priority.py)). A running Session is never pre-empted. When work fails, the failure is recorded and the task type's declared failure rule applies: back to Ready, Abandoned, or Blocked on the owner with a Note through the Manager.

## Gates

**Agents read and stage; applying acts.** In a Session an agent may read whatever its Policy allows, publish domain requests, create Tasks and stage Deliverables: a pull request, a change to records, a draft message, a document, a data change, proposals. It never changes the world directly: the Tool calls that change things are declared in its app's manifest, and Policy's capability scope denies them except when a staged Deliverable is applied or a code Task acts within its scope.

A staged Deliverable is a Step's result held at a gate: *merge a pull request*, *add a calendar entry*, *send a reply*. As soon as it passes its gate, the Task engine submits the Request to apply it, handled by the capability of the app that owns the change. A gate in front of a change to the app's own plan (accepting a Task's plan, changing a Project's breakdown) is decided the same way:

| Autonomy | What happens at a gate |
|---|---|
| Always ask | Held: the leading app's Manager raises a Decide or Review Note; applied only on approval |
| Propose then act | Not offered until the specification settles its meaning |
| Act and report | Applied; the Manager raises an Info Note |
| Act silently | Applied; recorded in History only |

Something that must happen in the world before work can continue (send a message, then handle the reply) is two Tasks, not one Session. Within one Task, though, one Step may change the world and a later Step react to what comes back: push a pull request, then address the comments on it.

## Work spanning apps

When a domain request is answered by several apps, each part is applied under the Policy of the app that owns it. The publishing app leads: its Manager raises the Notes, one for each part as that part is ready, asking about what needs the owner and reporting what does not. Where the apps' parts conflict, the publishing Task is Blocked on the platform app, whose Manager decides or escalates to the owner.

## Projects

The Task engine holds Projects. The active ones are ranked 1, 2, 3 and so on across all apps, with no ties: a created or reopened Project takes the bottom rank, a done or abandoned one gives its rank up, and the owner moves one by Request. A paused Project stays active, so its Facts are still reacted to: the next Step of a Task under way is recorded and waits as pending, while the next Task is left Ready until the Project is unpaused. A Project's last activity is a Monitoring measure; a silent Project reaches the owner as a Decide Note (continue or abandon) through the owning app's Manager. Knowledge scoped to a Project, or to the subject it acts on, lives under that scope in the Knowledge repo.

## Policy and the ratchet

Autonomy is held per app, per gate, in `core.db`, with the trust settings. Every change applied, corrected or declined at a gate records an outcome; the Ratchet promotes a gate after a run of sound outcomes and demotes it on a bad one. It never promotes a gate that no eval case covers (Invariant 3), and never evaluates a change to the platform, whose gate is pinned at always-ask (Invariant 2). The owner changes Policy through a Request, from a Note or from an Open Session's capture; trust levels change only that way.

## Sessions

Every agent Session runs in its own **rootless container** holding:

- the Task's **workspace**;
- the in-scope parts of the **Knowledge repo**, mounted read-only by the Knowledge component, so scope is enforced by what is mounted;
- **pi** in RPC mode, driven by the Session runner over stdio;
- network limited to the broker and the model gateway, plus what its task type adds.

pi's own shell and file tools are therefore confined to the workspace, and everything beyond it goes through the broker, which records what the Session reads and its lowest trust level. An app may name a setup command for the workspace; the Session runner runs it where pi runs, before pi starts.

**pi is a harness, nothing more.** Core drives it through its RPC mode (JSONL over stdio), not its in-process SDK, which suits a Python Core across a container boundary. Orchestration, durable state, approvals and memory belong to Core (Tasks, the route, held Requests, Knowledge), so no agent framework that brings its own is used. Every platform behaviour a Session needs (staging a Deliverable, publishing a domain request, reading History) is a Tool served through the broker, never a pi extension, so the harness stays replaceable: Core's pi integration is one module, and another harness would be a sibling module.

**Modes.** Unattended Sessions report to their Task. Attended Sessions stream to the PWA, where the owner can steer. Open Sessions are started by the owner with no Task and end in a mandatory capture: a new Project or Task, a Knowledge change, a Policy change, or explicitly nothing. Captured changes follow their normal review path.
