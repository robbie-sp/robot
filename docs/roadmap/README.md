# Roadmap: from robot today to the target platform

## Purpose and how to read this

This folder is a **proposal**, and the only record of what the target ([specification](../specification.md), [architecture](../architecture/README.md), [Development](../../apps/development/specification.md)) has that the code does not. It holds one brief per project and the list of upkeep findings, and this overview orders the projects. Each change keeps it current, in the same pull request:

- what it builds is deleted or shrunk here, and what the code cannot say goes in the README beside the code;
- what it finds out about work not yet built (a constraint, a decision, a new gap) goes into that entry;
- a defect or improvement that no brief or gap table holds goes in [Upkeep findings](upkeep-findings.md).

How to read it:

- Each brief states an outcome, scope, dependencies, PR-sized Tasks and a done-when ([`TEMPLATE.md`](TEMPLATE.md)). Briefs are high level and hold no implementation steps.
- Nothing here is a commitment. The owner reorders, drops or defers anything, and the decisions that matter are collected [below](#decisions-for-the-owner).
- To start a project, create a Project in Development with the brief as its goal. Project design then turns the brief's Tasks into a design, and the brief's **Done when** is the Project's acceptance test. Task numbers in a brief are stable names for cross-references, and the Project may split or merge them.
- "Start" is not "finish". A later project begins as soon as the Tasks it names have landed, as the [hard edges](#dependency-graph) show.

## Ordered projects

| # | Project | Outcome in one line | Depends on | Phase and lane |
|---|---|---|---|---|
| 3 | [Upkeep and quality](upkeep-and-quality.md) | Periodic health reviews read a repository and build the findings no Project needs. | — | 1, Upkeep |
| 4 | [Operations](operations.md) | A dead or stuck platform is noticed, backups are off-site and proven, deploys are gated, `doctor` works. | Platform Task 1 | 1, Operations |
| 5 | [Client UI: PWA, A2UI Views and Linux desktop](client-ui-pwa-views-linux.md) | One installed PWA over the tailnet with push, fingerprint, rich Notes, A2UI Views and Session consoles. | — | 2, UI |
| 6 | [Knowledge, Evals, Ratchet and Learnings](knowledge-evals-ratchet-learnings.md) | Verification sets, a Ratchet that promotes only covered gates, scoped Knowledge, and a Learnings app that proposes. | 4 for some Tasks | 2, Learning |
| 7 | [Platform app and front door](platform-app-and-front-door.md) | Owner Notes are understood and routed by an agent; unclaimed items are triaged; one place raises Monitoring and Learnings Notes. | 4, 6 for some Tasks | 3, Platform |
| 8 | [Client UI: Android](client-ui-android.md) | The PWA proven and laid out on a phone, with a recorded decision on a native shell. | 5 (Tasks 2–11); Core for OAuth | 3, UI |
| 9 | [Migrating existing robot domains](migrating-existing-domains.md) | Scheduler, kid-admin and fitness run as apps; Routines, orchestrator, messenger and Drive state are gone. | 4, 5 (Task 6), 6, 7 | 4, Migration |
| 10 | [Session isolation: containers and model gateway](session-isolation.md) | Gates bind agents: each Session is isolated with network only to the broker and the gateway, and the shell holds no credentials. | 4 (Task 12) | 5, Core |
| 11 | [Development: Task graph and plan check](development-task-graph.md) | A Project's Tasks form a dependency graph that runs in parallel, and each merge triggers a check on the unfinished Tasks. | — | Any, Development |
| 12 | [Session outcome: deliverable, messages and questions](session-outcome-and-messages.md) | Every Session reports one outcome shape; messages are free text read from History, and Core checks a deliverable only where a gate reads it. | — | Any, Core |
| 13 | [Seeing what's happening](seeing-whats-happening.md) ([UI design](../design/seeing-whats-happening.html)) | The client shows each active Task's stage, each running Session, and what passed between the Manager, Sessions and the owner. | — | Any, Core |

The order follows the goal. Session isolation is last: until it lands, Sessions run on the host and the owner accepts that an agent's shell is not confined, and every earlier project holds the rules in [its brief's](session-isolation.md) first risk that keep the later move cheap. Operations is early because backup and the deploy gate guard every project after it, and because migration cannot go live without them.

[Superpowers gap analysis](superpowers-gap-analysis.md) is a small project of its own: the gaps still to restore in Development's Skills. [Core](#core) lists gaps that belong to no project, what the Core completion that briefs cite left out among them.

## Dependency graph

Solid arrows are hard dependencies on named Tasks, dashed arrows are for part of a project only. The table under the graph names the Task-level edges.

```mermaid
flowchart LR
  U["3 Upkeep and quality"]
  O["4 Operations"]
  P["5 Client UI: PWA, Views, Linux"]
  K["6 Knowledge, Evals, Ratchet, Learnings"]
  F["7 Platform app and front door"]
  A["8 Client UI: Android"]
  M["9 Migrating domains"]
  I["10 Session isolation"]

  F -.-> O
  O -.-> K
  O -.-> F
  O --> M
  P --> A
  P -.-> M
  K -.-> F
  K --> M
  F --> M
  O -.-> I
```

Task-level hard edges:

| From | To | Why |
|---|---|---|
| Operations 12 (deploy gate) | Session isolation 3, 4 | Both change how every Step runs. |
| Platform 1 (`apps/platform/`) | Operations 2 | The fixed-code role lives in that app. |
| Operations 1–2 | Platform 5, Knowledge 17 | Measures and Monitoring Notes. |
| Operations 9 | Platform 8 | The liveness-independence test. |
| Operations 4 (Ledger) | Migration 10 | `robot-log` is replaced by the Ledger. |
| Operations 7–8 (backup and restore proven) | Migration go-live (Tasks 4, 6, 8) | State then exists only in `core.db` and its backup. |
| Knowledge 6 and Platform 3, 5 | Platform 6, then 7 | Routing eval cases, then the cut-over. |
| Knowledge 8–10 | Migration 5 | Kid-admin Knowledge. |
| Knowledge 13 | Migration 10 | Learnings replaces `*-memory.md`. |
| Knowledge 1, 5, 6 | Migration (any gate above the floor) | Fixtures and Ratchet before a gate rises. |
| PWA 13 (Open Sessions) | Knowledge 12 | The capture path for Knowledge changes. |
| PWA 5 and 6 | Android 6 | Push and WebAuthn are what Android verifies. |
| PWA 6 (Web Push) | Migration 4 | The morning brief is read on a phone. |
| Platform 1–3 and 7 | Migration 9 | The orchestrator is retired only when the front door has replaced it. |

## Parallel lanes

Two constraints bind, and both are working assumptions for the owner to correct.

- **Owner review.** Every platform PR is always-ask (Invariant 2), so review time is the real limit. Assumption: **at most two projects in build at once, and at most one of them touching `platform/core/` heavily.** A project's own lanes are serialised by the review rate, not by file conflicts.
- **rob-mini.** Sessions, CI and Playwright share the one machine, and later Session isolation's containers or sandboxes. Assumption: **two Sessions at a time (`max_sessions`), the limit later revisited from measured load.**

Phases are sequence, not calendar. Within a phase, "lane" means work that can proceed together if capacity allows.

| Phase | Lanes (build) | Notes |
|---|---|---|
| 1 | **Operations** (monitoring, backup, then deploy). | Platform Tasks 1–2 land early here. Evals and Ratchet (Knowledge Lane A) can start beside it on today's gates. **Upkeep**'s trial review is small and goes first. |
| 2 | **PWA** Lanes A and B; Lane C after its Task 3. **Knowledge**: Lane A, then B (documents first), then C. | PWA and Knowledge touch different code, so they pair. |
| 3 | **Platform app** (Tasks 1–2 go in phase 1). **Android** (follows PWA 2, 5, 6; design Tasks start any time). | Android needs owner time on a real device, which is a cost in itself. |
| 4 | **Migration**: design and harness (Tasks 1–2) can start early because they only read Drive. The pilot waits for the Operations, Knowledge and push Tasks above. | Kid-admin and fitness can then run as separate lanes after the scheduler. |
| 5 | **Session isolation**: the spike (Task 1) can run at any time; the rest follows every project above. | It touches `platform/core/` and how every Step runs, so it builds alone. |

## Milestones

| # | Milestone | Complete when | What the owner notices |
|---|---|---|---|
| 2 | Safe to leave alone | Operations Tasks 7–10 (with 1–3). | A dead or stuck platform emails the owner, a daily liveness Note arrives and a restore has been proven. |
| 4 | Phone and desktop | PWA Tasks 2, 5, 6; then Android done. | The installed PWA with push and fingerprint, then the phone checked on a real device. |
| 5 | It learns | Knowledge Lane A, then Task 13 onwards. | Gates ratchet from eval cases; Learnings proposes cases, Knowledge changes and Skill changes. |
| 6 | One door | Platform Task 7. | Owner Notes are understood and routed, with a reply saying where they went. |
| 7 | Domains moved | Migration Task 11. | The Routines are gone and scheduler, kid-admin and fitness are Notes from Triggers in Core. |
| 8 | Gates bind | Session isolation done. | Agent Sessions run isolated; the shell holds no credentials and everything goes through the broker and the gateway. |

## Cross-cutting risks

- **Owner review capacity** is the limit. Always-ask platform PRs make each project owner-review bound. Mitigation: the two-project assumption above, and small PRs.
- **rob-mini load.** Sessions, CI and Playwright share one host, and later isolated Sessions. Mitigation: the concurrency limit (built), and CI on GitHub.
- **Agents' shells are unconfined** until Session isolation, the last project. Gates bind the Manager and the broker only, and host dependencies pile up for its cut-over. Mitigation: the rules in [Session isolation's](session-isolation.md) first risk, held by every project before it.
- **Deploy without a test gate** until Operations 12. App table ownership went ahead without one, by the owner's acceptance.
- **Review trial times for migration.** Two weeks for the scheduler pushes the final milestone out regardless of build speed.
- **Accumulated decisions.** The decisions below block work if left late. Each has a proposed answer and the Task that needs it first.
- **Personal data.** Knowledge holds personal pages and the backup holds secrets. The key must live off the host, and each manifest's Knowledge scope needs review.
- **Unofficial APIs** (Hevy, Garmin) and a young A2UI and pi 0.x can change underneath. Each is kept behind one seam (Tool server, renderer, one settings file).

## Decisions for the owner

Ordered by when each is first needed. Each has a proposed answer. Briefs link to the decision they need and do not copy it.

| # | Decision | Proposed answer | First needed |
|---|---|---|---|
| 6 | Off-site store, backup key location and the check-in service. | An encrypted private remote, the key stored off the host, healthchecks.io or similar to an email that reaches the owner. | [Operations 7, 10](operations.md) |
| 8 | Passkey recovery route for a lost device. | A second enrolled authenticator, with a documented offline recovery code. | [PWA 5](client-ui-pwa-views-linux.md) |
| 9 | Platform: the trial length for the front door, and one matter versus several Notes. | Two weeks; defer one-matter until evidence from two or more domains. | [Platform 7, 10](platform-app-and-front-door.md) |
| 10 | Migration: whether it waits for Android, trial lengths, Telegram and WhatsApp removal, and the Hevy and Garmin APIs. | Do not wait; two weeks for the scheduler and one Sunday cycle for fitness; drop Telegram and delete WhatsApp; keep the APIs behind Tool servers. | [Migration 4, 9, 11](migrating-existing-domains.md) |
| 11 | Where Knowledge's checkout lives and its remote. | A directory outside the worktrees owned by Core's user, with a private remote. | [Knowledge 8](knowledge-evals-ratchet-learnings.md) |
| 12 | Review and rob-mini capacity assumptions above. | Two projects at once, one in `platform/core/`. | Phase 1 |
| 13 | How Sessions are isolated, and how model calls authenticate. | Decide from the spike. Credential: an API key, or a long-lived subscription token swapped by the gateway; not a gateway that refreshes pi's login. | [Session isolation 1](session-isolation.md) |

The question of who creates `apps/platform/` is decided in the briefs (Platform Task 1 first), not left to the owner. Each brief's *Risks and open questions* holds the rest, linked from here by project and not repeated.

## Core

Gaps that belong to no project above. Build each when a project first needs it.

| Gap | Today |
|---|---|
| [Domain requests](../architecture/route.md#domain-requests-across-apps) create child Tasks in every app that handles them | One is recorded and nothing acts on it |
| Every Policy decision is a Fact | A denial raises without one, except for a broker Tool call |
| A [staged Deliverable](../architecture/work-sessions.md#gates) is applied when it passes its gate | It is written to a file and never applied |
| Autonomy and capability scope change by Request, and scope follows manifests | Scope is a fixed table in [`scope.py`](../../platform/core/policy/scope.py); only trusting an originator changes Policy |
| Failure rules: Ready, Abandoned or Blocked | Only `retry_once_then_block` |
| Tasks have a performer and a date | Neither; no Tasks for the owner |
| Apps can be Paused and Retired | Nothing sets an app's lifecycle |
| Skills shared across apps | No platform tier |
| Managers are started by their app's Triggers | No app declares a Trigger; Development's code starts its own Steps |
| Sources for mail, calendars, accounts and the web, and sweeps on a hook | GitHub only |
| Attended and Open Sessions, on the server side | Every Session is unattended |
| A Note grants a channel or Tool access, carrying its OAuth consent | No consent or authorisation flow |
| Apps offer their own Tool servers | Only Core's Tools |

## Development

Gaps in the Development app that no brief holds.

| Gap | Today |
|---|---|
| An independent design review before a design gate | The design's author reviews it |
| A second-model external reviewer (optional) | One model family reviews |
| The owner is asked [once](../specification.md#manager) | A Manager move on a Task, other than one retry when the validate rounds are spent, asks before anything is done |

## Deferred

Not planned. Each can be added without reshaping the architecture.

| Deferred | Seam |
|---|---|
| One lead app per item when several react to it | Claims declared with the new-item filters; Monitoring counts multi-app reactions |
| Content forwarded by a Trusted person treated as Unknown | Sources' trust assignment |
| Linking related Notes, or richer context in a Note | Note bodies |
| Trust thresholds per gate (never send mail in response to an Unknown sender) | Policy's decision already receives the gate and the source trust |
| Containers for Tool servers and code Tasks | The Session runner's container support |
| Model tiers per task type and per-Session cost ceilings | Model gateway |
| A second harness | A sibling of the pi module |
| Network allowlists per task type | Container network profiles |
| MCP Apps for Views the catalog cannot express | The catalog and a sandboxed frame |
| Search, describe and call bridge for large Tool catalogs | Broker |
| Automated restore drills | A platform Trigger and a Monitoring measure |
| Offline answering with queued responses | Client protocol |
