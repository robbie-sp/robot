# Roadmap: from robot today to the target platform

## Purpose and how to read this

This folder is a **proposal**. It holds one brief per project, and this overview orders them. Together they take robot from today's state ([platform architecture §24](../../context/platform-architecture.md)) to the full target of the [specification](../../context/specification.md) and [architecture](../../context/platform-architecture.md): standards and Skills first, then Core and the Development app, the Linux and Android client, operations and learning, then migration of the existing domains, and last, isolating Sessions behind a model gateway.

- Each brief states an outcome, scope, dependencies, PR-sized Tasks and a done-when ([`TEMPLATE.md`](TEMPLATE.md)). Briefs are high level and hold no implementation steps.
- Nothing here is a commitment. The owner reorders, drops or defers anything, and the decisions that matter are collected [below](#decisions-for-the-owner).
- To start a project, create a Project in Development with the brief as its goal. Project design then turns the brief's Tasks into a design, and the brief's **Done when** is the Project's acceptance test. Task numbers in a brief are stable names for cross-references, and the Project may split or merge them.
- "Start" is not "finish". A later project begins as soon as the Tasks it names have landed, as the [hard edges](#dependency-graph) show.

## Ordered projects

| # | Project | Outcome in one line | Depends on | Phase and lane |
|---|---|---|---|---|
| 1 | [Standards and Skills foundation](standards-and-skills-foundation.md) | Sessions and owner work follow one written process; every PR is checked; UI changes carry screenshots. | Nothing | 0, Standards |
| 2 | Core completion (built; [architecture §24](../../context/platform-architecture.md) lists what remains) | Sessions behind a broker, Sources with trust, manifest-driven Steps, Triggers and state per app, a concurrency limit. | 1 (Task 4) | 1, Core |
| 3 | [Development app to target state](development-app.md) | Every layer of the process (design to Project validate) with flags, stacked Tasks and an agent Manager. | 1; 2 for the **[Core]** Tasks | 1, Development |
| 4 | [Operations](operations.md) | A dead or stuck platform is noticed, backups are off-site and proven, deploys are gated, `doctor` works. | 1 (Task 3); Platform Task 1 | 1, Operations |
| 5 | [Client UI: PWA, A2UI Views and Linux desktop](client-ui-pwa-views-linux.md) | One installed PWA over the tailnet with push, fingerprint, rich Notes, A2UI Views and Session consoles. | 1 (Tasks 3, 12); 2 for Lane C | 2, UI |
| 6 | [Knowledge, Evals, Ratchet and Learnings](knowledge-evals-ratchet-learnings.md) | Verification sets, a Ratchet that promotes only covered gates, scoped Knowledge, and a Learnings app that proposes. | 1; 2, 3, 4 for some Tasks | 2, Learning |
| 7 | [Platform app and front door](platform-app-and-front-door.md) | Owner Notes are understood and routed by an agent; unclaimed items are triaged; one place raises Monitoring and Learnings Notes. | 2, 3 (Task 14), 4, 6 for some Tasks | 3, Platform |
| 8 | [Client UI: Android](client-ui-android.md) | The PWA proven and laid out on a phone, with a recorded decision on a native shell. | 5 (Tasks 2–11); 2 for OAuth | 3, UI |
| 9 | [Migrating existing robot domains](migrating-existing-domains.md) | Scheduler, kid-admin and fitness run as apps; Routines, orchestrator, messenger and Drive state are gone. | 2, 3 (Task 14), 4, 5 (Task 6), 6, 7 | 4, Migration |
| 10 | [Session isolation: containers and model gateway](session-isolation.md) | Gates bind agents: each Session is isolated with network only to the broker and the gateway, and the shell holds no credentials. | 2 (Tasks 1–3), 3, 4 (Task 12) | 5, Core |

[Agentic review](../projects/agentic-review/design.md) runs before project 3. It changes how Development reviews its work: lens subagents with refutation, a review ledger, Steer Notes, a review in the merge Note, and a deep review and refactor closing each Project. It is built outside Development as a stack of pull requests ([plan](../projects/agentic-review/plan.md)), and parts of project 3's Tasks 1, 3, 8 and 11 come from it.

The order follows the goal. Session isolation is last: until it lands, Sessions run on the host and the owner accepts that an agent's shell is not confined, and every earlier project holds the rules in [its brief's](session-isolation.md) first risk that keep the later move cheap. Operations sits in phase 1 and not later because backup and the deploy gate guard every project after it, and because migration cannot go live without them.

Four small projects improve Development's Skills, as agentic review improved its review. They touch little outside `apps/development/` and can run beside Core and Operations, ideally before project 3's Tasks 4–5 wire in the design Steps:

- [Skill improvements](skill-improvements.md): recommended changes by Skill, mostly to the design Skills, and a new `ui-verification` Skill.
- [Spike](spike.md): a spike Step the Manager runs when a planning Step needs evidence, and its `spike` Skill.
- [Skill testing](skill-testing.md): restores superpowers' method for testing a Skill change to `skill-writing`. Best landed before the others, so their changes are tested by it.
- [Superpowers gap analysis](superpowers-gap-analysis.md): what the other Skills dropped when trimmed from superpowers, and what to restore.

## Dependency graph

Solid arrows are hard dependencies on named Tasks, dashed arrows are for part of a project only. The table under the graph names the Task-level edges.

```mermaid
flowchart LR
  S["1 Standards and Skills"]
  C["2 Core completion"]
  D["3 Development app"]
  O["4 Operations"]
  P["5 Client UI: PWA, Views, Linux"]
  K["6 Knowledge, Evals, Ratchet, Learnings"]
  F["7 Platform app and front door"]
  A["8 Client UI: Android"]
  M["9 Migrating domains"]
  I["10 Session isolation"]

  S --> C
  S --> D
  S --> O
  S --> P
  S -.-> K
  C --> D
  C -.-> K
  C -.-> P
  C -.-> F
  C --> M
  D -.-> K
  D -.-> F
  D -.-> M
  F -.-> O
  O -.-> K
  O -.-> F
  O --> M
  P --> A
  C -.-> A
  P -.-> M
  K -.-> F
  K --> M
  F --> M
  C --> I
  D --> I
  O -.-> I
```

Task-level hard edges:

| From | To | Why |
|---|---|---|
| Standards 4 (Skill layout) | Session profile | The profile loads Skills from that layout; it can start against a stub directory. |
| Session profile | Development 11 | Development wires Skills into Sessions and cuts the prompts (Standards 11 moved here). |
| Manifest-driven Steps | Development 6 | Core runs the sequence the manifest declares. |
| Triggers as data | Development 10, Platform 4, Knowledge 13, Migration 3 | Manager, front-door, Learnings and the migrated morning-brief Triggers are rows. |
| Session profile, capability broker, trust tracking | Session isolation 3 | The isolated Session mounts the profile, and the broker is its only route out. |
| Operations 12 (deploy gate) | Session isolation 3, 4 | Both change how every Step runs. |
| Broker and trust tracking → reaction check | Migration 5 | Kid-admin reads untrusted mail through the reaction check. |
| App table ownership | Migration 3 | The write guard holds each app's tables to its own projectors. |
| Standards 12 (minimal Playwright harness) | PWA 1 | PWA extends the harness. |
| Development 14 (`apps/shared/`) | Platform 2, Migration 1 | Both read or extend the domain-request vocabulary. |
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
| Development 12 and the Invariant 2 decision | Knowledge 16, Platform 4 and 9 | Whether Skill and prompt changes under `apps/` ratchet. |

## Parallel lanes

Two constraints bind, and both are working assumptions for the owner to correct.

- **Owner review.** Every platform PR is always-ask (Invariant 2), so review time is the real limit. Assumption: **at most two projects in build at once, and at most one of them touching `platform/core/` heavily.** A project's own lanes are serialised by the review rate, not by file conflicts.
- **rob-mini.** Sessions run on the host, held to a limit by the concurrency limit (built; architecture §9). Sessions, CI and Playwright share the one machine, and later Session isolation's containers or sandboxes. Assumption: **two Sessions at a time (`max_sessions`), the limit later revisited from measured load**, with owner-initiated work first.

Phases are sequence, not calendar. Within a phase, "lane" means work that can proceed together if capacity allows.

| Phase | Lanes (build) | Notes |
|---|---|---|
| 0 | Standards, and Development Task 3. | Tasks 1–4 are small. Design Tasks for Core, Operations and Android may overlap. Development Task 3 takes working documents out of repositories. It needs nothing else, and every Project before it adds design files to its repository only to remove them. |
| 1 | **Core** (Lane A first, then B, C, E; Lane D alone). **Development** (all but the **[Core]** Tasks). **Operations** (monitoring, backup, then deploy). | Only two of the three build at once; which pairing is the owner's choice. Proposed: Core with Development, and Operations in the gaps. Operations avoids the week of the app table ownership work. Platform Tasks 1–2 and Development Task 14 land early here. Evals and Ratchet (Knowledge Lane A) can start beside Development on today's gates. |
| 2 | **PWA** Lanes A and B start once its harness lands; Lane C waits for Core's Session Tasks. **Knowledge**: Lane A, then B (documents first), then C. | PWA and Knowledge touch different code, so they pair. |
| 3 | **Platform app** (agent Tasks need Triggers as data (built); Tasks 1–2 go in phase 1). **Android** (follows PWA 2, 5, 6; design Tasks start any time). | Android needs owner time on a real device, which is a cost in itself. |
| 4 | **Migration**: design and harness (Tasks 1–2) can start early because they only read Drive. The pilot waits for the Core, Operations, Knowledge and push Tasks above. | Kid-admin and fitness can then run as separate lanes after the scheduler. |
| 5 | **Session isolation**: the spike (Task 1) can run at any time; the rest follows every project above. | It touches `platform/core/` and how every Step runs, so it builds alone. |

## Milestones

| # | Milestone | Complete when | What the owner notices |
|---|---|---|---|
| 1 | Process | Standards done. | Development runs from Step Skills behind a PR gate that blocks on failing checks, and UI PRs carry before and after screenshots. |
| 2 | Safe to leave alone | Operations Tasks 7–10 (with 1–3). | A dead or stuck platform emails the owner, a daily liveness Note arrives and a restore has been proven. |
| 3 | Full Development process | Development Tasks 1–7. | Design, plan, execute and validate at every layer, flags become Notes, and a Project cannot validate with a flag open. |
| 4 | Phone and desktop | PWA Tasks 2, 5, 6; then Android done. | The installed PWA with push and fingerprint, then the phone checked on a real device. |
| 5 | It learns | Knowledge Lane A, then Task 13 onwards. | Gates ratchet from eval cases; Learnings proposes cases, Knowledge changes and Skill changes. |
| 6 | One door | Platform Task 7. | Owner Notes are understood and routed, with a reply saying where they went. |
| 7 | Domains moved | Migration Task 11. | The Routines are gone and scheduler, kid-admin and fitness are Notes from Triggers in Core. |
| 8 | Gates bind | Session isolation done. | Agent Sessions run isolated; the shell holds no credentials and everything goes through the broker and the gateway. |

## Context documents to update

Each project's **last Task updates its rows**, so the context update is part of that project's done-when and not a separate Task. This table names sections only. Section numbers are those of [`platform-architecture.md`](../../context/platform-architecture.md) unless stated.

| Project | Documents and sections that change when it lands |
|---|---|
| 1 Standards | `AGENTS.md` and the root `README.md` (check and layout); §13's link to `design/desktop-ui.md`; Development [implementation-decisions](../../context/development/implementation-decisions.md) §1–5 (record what was built). |
| 2 Core | §24: delete the broker, Sources, trust, table-ownership, manifest-Step, Trigger, standalone-Task and concurrency items. §23: concurrency answered. §8, §9, §14, §20 (what is no longer deferred). |
| 3 Development | Development [architecture](../../context/development/architecture.md) §2, §3, §6, §7, §10 (the branch-per-Project question answered); §24 "Development short of its architecture", manifest-Step and `apps/` merge items; the specification's wording on Tasks without Projects and standalone Tasks. |
| 4 Operations | §14, §15, §17, §18; §24 banner, deploy, backups and "not yet built" Monitoring items; the specification's open questions on cost. |
| 5 PWA | §13 and the gaps against `design/desktop-ui.html`; §24 "A localhost client" and the client items; §12 (Notes, Views); `design/desktop-ui.md`. |
| 6 Knowledge | The specification's Knowledge, Evals and Ratchet sections; §16, §20, §21 (fixture format), §24 (`has_verification_set`, Ratchet, Knowledge); Development decisions on evals. |
| 7 Platform | §7, §12, §15, §23 (one matter versus several Notes), §24 front-door item; every reference to `apps/noticeboard/`. |
| 8 Android | §13 and §23 (PWA limits); the native-shell decision record; `design/desktop-ui.md` phone section. |
| 9 Migration | `robot/ARCHITECTURE.md` (replaced by a pointer); `AGENTS.md` layout and README; every mention of the orchestrator, `r-messenger`, Routines and Drive state; the specification if the domain-request vocabulary needs wording. |
| 10 Session isolation | §10 (what Task 1 decides); §24 "Sessions on the host" and gateway items; §20 seams that name the container. |
| Skill improvements | Development [specification](../../context/development/specification.md) §8 and [architecture](../../context/development/architecture.md) §4 (`ui-verification`). |
| Spike | Development [specification](../../context/development/specification.md) §3 and [architecture](../../context/development/architecture.md) §2 and §4 (the spike Step and its Skill). |
| Skill testing | Development [implementation decisions](../../context/development/implementation-decisions.md) §2 (the `writing-skills` row). |

## Reconciliations made in the briefs

The briefs were read against each other. Each change below is one edit, keeping Task numbers stable.

| Matter | Resolution |
|---|---|
| Thin prompts and the Session profile were claimed by Standards 11, Core completion and Development 11. | Core completion built the profile. Development 11 wires Skills and cuts the prompts. Standards 11 is marked moved. |
| Playwright was owned by Standards 12 and PWA 1. | Standards 12 adds a minimal harness under `platform/ui` and the screenshot convention. PWA 1 extends it. |
| The `apps/shared/` domain-request vocabulary had no builder. | New Development Task 14 creates it; Platform 2 and Migration 1 build on it. |
| `apps/platform/` was created by both Operations 2 and Platform 1. | Platform 1 lands first; Operations 2 builds on it. |
| Knowledge 12 used the Open Session capture path without naming it. | Dependency on PWA 13 added; the push to a remote can proceed alone. |
| The fixed-code Manager role appears in Operations and Platform. | Each brief now links to the other; the split is stated in both. |
| Operations' lane counts did not match its Task lanes. | Deploy and recovery lane corrected to Tasks 9–12. |
| Invariant 2's reach is needed by Development 12, Knowledge, Platform and Core. | Recorded once, as Decision 1 below; Development and Knowledge link here. |
| Platform depends on Development; Operations says it needs nothing from it. | Not a conflict: Platform needs Development Task 14, Operations does not. Both stated. |
| Containers and the model gateway (formerly part of Core completion) blocked Knowledge 10, Migration and the Ledger's source, though none needs isolation to work. | They form Session isolation, the last project. They are marked moved; Knowledge, Operations and Migration proceed on the host path. |

Other Task-number citations (Migration's many, Platform's, Android's) were checked against their targets and were correct.

## Cross-cutting risks

- **Owner review capacity** is the limit. Always-ask platform PRs make each project owner-review bound. Mitigation: the two-project assumption above, and small PRs.
- **rob-mini load.** Sessions, CI and Playwright share one host, and later isolated Sessions. Mitigation: the concurrency limit (built), and CI on GitHub unless the check needs the host (Decision 2).
- **Core is the hub.** A slip there stalls Development 6 and 11, Platform, Knowledge and Migration. Each brief names a fallback: Development proceeds without its **[Core]** Tasks, Knowledge uses code Triggers and `core.db`, Migration ships scheduler with a Tool-server read.
- **Agents' shells are unconfined** until Session isolation, the last project. Gates bind the Manager and the broker only, and host dependencies pile up for its cut-over. Mitigation: the rules in [Session isolation's](session-isolation.md) first risk, held by every project before it.
- **Deploy without a test gate** until Operations 12. App table ownership went ahead without one, by the owner's acceptance.
- **Review trial times for migration.** Two weeks for the scheduler pushes the final milestone out regardless of build speed.
- **Accumulated decisions.** Thirteen decisions, below, block work if left late. Each has a proposed answer and the Task that needs it first.
- **Personal data.** Knowledge holds personal pages and the backup holds secrets. The key must live off the host, and each manifest's Knowledge scope needs review.
- **Unofficial APIs** (Hevy, Garmin) and a young A2UI and pi 0.x can change underneath. Each is kept behind one seam (Tool server, renderer, one settings file).
- **Drift.** Skills written before their Steps exist (`project-design`, `task-design`) may drift. Mitigation: owner use at once, and Development may revise.

## Decisions for the owner

Ordered by when each is first needed. Each has a proposed answer. Briefs link to the decision they need and do not copy it.

| # | Decision | Proposed answer | First needed |
|---|---|---|---|
| 1 | Invariant 2's reach: is the `apps/` pin narrow (manifest Policy, capabilities, Manager only) or does it cover Skills and prompts? | Narrow, so Skill and prompt changes can ratchet. Decide before Core's phase starts; it also constrains Platform 4 and 9 and Knowledge 16. | [Development 12](development-app.md) |
| 2 | CI host, and Playwright's home. | GitHub Actions, unless Core's tests need the host. Playwright under `platform/ui`. | [Standards 3 and 12](standards-and-skills-foundation.md) |
| 3 | The `AGENTS.md` and `CLAUDE.md` symlink. | Keep the symlink until the Routines are retired. | [Standards 1](standards-and-skills-foundation.md) |
| 4 | Concurrency limit and priority. | Owner-initiated first, then oldest Ready; limit from measured load, starting at two. | Answered in [architecture §9](../../context/platform-architecture.md) |
| 6 | Off-site store, backup key location and the check-in service. | An encrypted private remote, the key stored off the host, healthchecks.io or similar to an email that reaches the owner. | [Operations 7, 10](operations.md) |
| 7 | Branch per Project. | Defer until Task-by-Task review is shown to be the bottleneck. | [Development 13](development-app.md) |
| 8 | Passkey recovery route for a lost device. | A second enrolled authenticator, with a documented offline recovery code. | [PWA 5](client-ui-pwa-views-linux.md) |
| 9 | Platform: the trial length for the front door, and one matter versus several Notes. | Two weeks; defer one-matter until evidence from two or more domains. | [Platform 7, 10](platform-app-and-front-door.md) |
| 10 | Migration: whether it waits for Android, trial lengths, Telegram and WhatsApp removal, and the Hevy and Garmin APIs. | Do not wait; two weeks for the scheduler and one Sunday cycle for fitness; drop Telegram and delete WhatsApp; keep the APIs behind Tool servers. | [Migration 4, 9, 11](migrating-existing-domains.md) |
| 11 | Where Knowledge's checkout lives and its remote. | A directory outside the worktrees owned by Core's user, with a private remote. | [Knowledge 8](knowledge-evals-ratchet-learnings.md) |
| 12 | Review and rob-mini capacity assumptions above. | Two projects at once, one in `platform/core/`. | Phase 1 |
| 13 | How Sessions are isolated, and how model calls authenticate. | Decide from the spike. Credential: an API key, or a long-lived subscription token swapped by the gateway; not a gateway that refreshes pi's login. | [Session isolation 1](session-isolation.md) |

The question of who creates `apps/platform/` is decided in the briefs (Platform Task 1 first), not left to the owner. Each brief's *Risks and open questions* holds the rest, linked from here by project and not repeated.
