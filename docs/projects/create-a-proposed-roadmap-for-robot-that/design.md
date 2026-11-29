# Design: a proposed roadmap for robot

## Task 1: Roadmap brief: Standards and Skills foundation

### Plan

1. Create `docs/roadmap/` with `TEMPLATE.md`: the shared brief template (Title, Outcome, Scope in/out, Depends on, Can run in parallel with, Proposed Tasks, Done when, Risks/open questions). Later Tasks' briefs reuse it. If another Task has already created it, keep the existing file and conform to it.
2. Write `docs/roadmap/standards-and-skills-foundation.md` using that template, with the content set out under Design. It is one markdown file, in the vocabulary of `context/specification.md`, `context/platform-architecture.md` and `context/development/*`.
3. Check the brief against its sources:
   - Every claim about current state matches `platform-architecture.md` §24 and the repository (`platform/check`, `pyproject.toml`, `docs/superpowers/`, `apps/development/development/prompts/`).
   - Each source item in the Task description is covered: implementation-decisions §1–5 and Development spec §7 and §4.
   - Each proposed Task is PR-sized and ordered.
   - The brief uses one name per concept and has no stale cross-references.
4. Commit and push. No code, configuration or other Task's sections change.

Testing: the deliverable is a document, so the check is a review pass.
- `rg` for terms that conflict with the spec's vocabulary, such as "agent session" instead of Session and "workflow" instead of Step.
- Check that relative links resolve.
- Confirm the diff touches only `docs/roadmap/` and this design document.

### Design

**Shape of the brief.** One file per roadmap project, named for the project and not numbered. Order lives in the overview Task. The brief is high level, stating what and why with PR-sized Tasks and no implementation steps. This follows the Development standards: few documents, one home per fact, current or target tense.

**Why this project comes first.** Every later project is built by Development Steps and by the owner's pi sessions. Today:
- Step prompts carry the whole procedure (`apps/development/development/prompts/*.md`) and Sessions load no Skills (architecture §24).
- The standards of Development spec §7 exist only as prose.
- The repository has `CLAUDE.md`, no root README, and a leftover `docs/superpowers/`.
- The check script `platform/check` exists, but nothing runs it on a pull request and there is no test gate before deploy.

Landing standards and Skills first means the later work is built to the standards and needs fewer fixes. It also means the owner and Development follow one process (implementation-decisions §3).

**Proposed brief content** (to be written in step 2):

*Outcome.* The owner's pi sessions and Development's Sessions follow one written process: the Step Skills, the discipline Skills and the standards. The repository describes itself lightly (`AGENTS.md`, README), and every pull request is checked automatically, with a visual record where the change is UI. Step prompts shrink to framing.

*Scope, in:*
- `AGENTS.md` replaces `CLAUDE.md`, and a root README says how to build and check.
- `docs/superpowers/` is removed, after its desktop-UI design notes move beside `design/desktop-ui.html` or into platform architecture §13, and §13's link follows.
- The discipline Skills, trimmed from superpowers and rewritten to the specification:
  - test-driven development, debugging, verification
  - giving review (the `validate` core) and receiving review
  - writing plans and visual design
  - writing Skills
- New discipline Skills for judgement (spec §6), code standards, document standards, and pull-request management (yolo `git-*` skills as starting points).
- The Step Skills `project-design`, `project-plan`, `task-design`, `task-plan`, `execute`, `validate` and `cleanup`, in `apps/development/`. They call the discipline Skills and do not restate them.
- Thin Step prompts: unattended rules, Step context, outcome contract, and the Step Skill's name.
- The owner's pi sessions load the same Skills from `apps/development/`.
- A Playwright-based visual record convention for UI changes (impl-decisions §4).
- A CI workflow running the check script on pull requests, and a test gate on that script.

*Scope, out:*
- The new Steps' behaviour inside Core and the manifest (Project design, Task design, Project validate Steps; flags in outcomes). These belong to the Development app project. This brief delivers the Skills those Steps will name.
- Restricting a Session to exactly Development's Skills, which needs Core Session work (architecture §4, §9).
- Platform-tier Skills in `apps/shared/`, evals for the Skills, and the ratchet.
- Migrating the existing domain Skills under `.claude/skills/`.
- Deploy gating on checks. The foundation provides the gate (the check script); wiring it into deploy belongs to Operations.

*Depends on:* nothing. It is the first project.

*Can run in parallel with:* nothing that is built by Steps. Once the first Tasks land (below), Core and Operations design work can begin. Standards-only Tasks (README, `AGENTS.md`, CI) do not conflict with Skill-writing Tasks.

*Proposed Tasks* (each one PR), in order:
1. `AGENTS.md` replacing `CLAUDE.md`, plus a root README with build and check. Repo-wide references to `CLAUDE.md` are updated.
2. Move the desktop-UI design notes, remove `docs/superpowers/`, and fix platform architecture §13's link.
3. CI on pull requests running `platform/check`, with the test gate: a failing check blocks a green status. Includes the UI check (`platform/ui` exists).
4. Skill layout and loading convention: `apps/development/skills/<name>/SKILL.md`, how pi sessions find them (pi settings in the repo), and a proof that an owner session lists them. This is the seam Core's Session profile later reuses.
5. Standards Skills: code standards, document standards, judgement, and visual design. Spec §7 and §6 are the source, and the Skills reference them rather than copy them.
6. Process discipline Skills, copied and rewritten: test-driven development, debugging, verification, writing plans, writing Skills.
7. Review discipline Skills: giving review and receiving review.
8. Pull-request management Skill, from the yolo `git-*` skills. Task 4's convention applies; creating and updating, reading checks and feedback, responding, and rebasing a stacked branch.
9. Step Skills for the layers that exist today: `task-plan` (today's plan), `execute`, `validate`, `cleanup`, and `project-plan`. Each calls discipline Skills.
10. Step Skills for the layers not yet in the manifest, `project-design` and `task-design`, plus Project validate as a mode of `validate`. They are written now and are used by owner sessions immediately.
11. Thin Step prompts: the existing prompts are cut to framing plus a Step Skill name, and the Sessions load the Skills. This depends on Core's Session profile permitting the Skills (small change in Core). The Task's plan decides whether it sits here or in the Development app project.
12. Playwright visual-record convention: a harness in the repo, screenshots and traces kept per pull request, and the before-and-after pattern in the pull-request Skill. First exercised on the existing `platform/ui`.
13. Retire superpowers from owner sessions: after Tasks 5–10 a checklist against implementation-decisions §2 confirms every kept skill is copied; the owner then removes the user-level `git:github.com/obra/superpowers` package from pi settings (not a repo file), and a fresh session lists none of its skills.

*Done when:*
- A fresh pi session in the repository lists and uses every Skill above.
- Development's next Step runs from a thin prompt and a Step Skill, and a Step on a UI change yields before-and-after screenshots from Playwright.
- A pull request cannot show a passing status unless `platform/check` passes.
- `CLAUDE.md` and `docs/superpowers/` are gone, with no dangling links.
- A grep finds no standard stated in two places.

*Risks and open questions:*
- **Skill quality is unverified.** Skills are verified work (spec §8), but evals arrive only with the Knowledge/Evals project. Mitigation: owner review of each Skill PR, plus a first real Project run as a trial.
- **Step Skills for absent Steps.** Writing `project-design` and `task-design` before the manifest has the Steps risks drift. Mitigation: the owner uses them in pi at once, and the Development app project may revise them.
- **Loading from `apps/development/`.** pi is 0.x and its Skill discovery paths may change. Keep this behind one settings file.
- **Thin prompts need Core.** Removing procedure from prompts is only safe once Sessions load Skills. The Skills are loaded by Core's Session profile (arch §24's "no extensions, skills"), so Task 11 may have to follow a small Core change.
- **CI host.** GitHub Actions versus a runner on rob-mini is open. The check script needs `uv` and Node, and Core's test suite may need the host (Sessions use pi). The plan should choose the simplest.
- **Playwright's home.** The harness could live with `platform/ui` or at the root; choose with the Client UI project.
- **The name.** `CLAUDE.md` is also read by Claude Code for the legacy routines, so `AGENTS.md` needs a compatibility symlink or the legacy routines need a decision. Check before Task 1.

**Ordering reasoning.** The repository's own hygiene (1–3) comes first because it is cheap and every other PR is checked by it. The Skill layout (4) precedes any Skill so all are written once. Standards and discipline Skills (5–8) precede the Step Skills (9–10) because the Step Skills call them. Thin prompts (11) follow once the Skills exist. The visual record (12) is last because it needs the pull-request Skill to reference it. Tasks 5–8 are independent and may be done in any order or stacked.

## Task 2: Roadmap brief: Development app to target state

### Plan

1. Conform to `docs/roadmap/TEMPLATE.md` (unchanged).
2. Write `docs/roadmap/development-app.md`. The brief is the single home of the content: Outcome, Scope, Depends on, Parallelism, the 13 proposed Tasks (each marked **[Core]** where it needs Core work), Done when, and Risks. This section does not repeat it.
3. Check the brief against platform architecture §24, development architecture §2, §3, §6, §7 and §10, and the vocabulary of the specifications.
4. Only `docs/roadmap/development-app.md` and this design document change.

Testing: a review pass. Use `rg` for vocabulary conflicts and check that relative links resolve.

### Review changes

The owner objected to two overlapping files. The detailed design that duplicated the brief is removed, and the brief alone carries the content.

## Task 3: Roadmap brief: Core completion — sessions, sources and state

### Plan

1. Conform to `docs/roadmap/TEMPLATE.md` (unchanged).
2. Write `docs/roadmap/core-completion.md` with the content under Design. The brief is the single home of the content: Outcome, Scope, Depends on, Parallelism, the proposed Tasks, a shortcut-coverage table, Done when, Risks. It is one file, in the vocabulary of the specification and platform architecture, and states what and why, with no implementation steps.
3. Check it against platform architecture §8, §9, §10, §14, §19, §20, §23 and §24; the Standards and Development app briefs (the items they hand to Core: Skills in the Session profile, manifest-driven sequencing, Triggers as data, the `apps/` pin); and the code under `platform/core/`.
4. Only `docs/roadmap/core-completion.md` and this design document change.

Testing: a review pass. `rg` for vocabulary conflicts ("agent session", "workflow"), check that relative links resolve, and confirm every §24 Core shortcut maps to a Task and every Task is one PR.

### Design

**Name and shape.** `docs/roadmap/core-completion.md`, titled "Core completion: sessions, sources and state". This brief owns every change in `platform/core/`; Development, Operations and Knowledge briefs name the Core Tasks they need and this one orders them.

**Outcome.** Gates bind agents. An agent Session runs in a rootless container with only its workspace, Skills and in-scope Knowledge; everything else goes through a capability broker that applies Policy's capability scope and records what the Session read and its lowest trust level. Material reaches robot through Sources with trust assigned by Sources, not only by GitHub polling. Core runs the manifest's Step sequence, holds Triggers as data, gives each app its own state file, shows and creates Tasks without Projects, and schedules Sessions within a concurrency limit and a priority order, with model calls through a gateway.

**Scope in** (platform architecture §24 items, plus the §23 concurrency question):
- Containerised Sessions (§10), the capability broker, and the Session profile (named Skills plus `AGENTS.md`).
- Model gateway.
- Sources: reader contract, trust assignment from Policy, `ItemArrived`, a webhook adapter, a shared email reader, Session-started sweeps.
- Manifest-driven Step sequencing.
- Triggers as data.
- Per-app state files `state/<app>.db`.
- Tasks without Projects, shown and creatable.
- Concurrency limit and prioritisation.

**Scope out:**
- Step Skills and thin-prompt text: Standards and Skills foundation. This brief supplies the Session profile.
- The agent Manager, the Step sequence declared by Development, and the `apps/` merge pin: Development app (its Tasks 6, 10, 11, 12 name the Core work here; the pin is the owner's decision there).
- Monitoring Notes, the Ledger beyond what the gateway records, backup off-site, deploy gating and `doctor`: Operations.
- Knowledge component and the Ratchet: Knowledge, Evals, Ratchet and Learnings. This brief provides the read-only mount seam only.
- PWA, Web Push, A2UI Views: Client UI briefs. Showing Tasks without Projects in today's client is in; its redesign is theirs.
- Domain-specific readers (calendar, Garmin, Hevy, chat, school mail rules): Migrating existing robot domains. This brief delivers the reader contract and one proving reader.
- Deferred items of §20 (lead app per item, egress proxy per task type, containers for Tool servers and code Tasks, model tiers and cost ceilings, second harness).

**Depends on:**
- Standards and Skills foundation, for the Skill layout (its Task 4) that the Session profile loads. The profile Task can start against a stub directory.
- Nothing else.

**Can run in parallel with:**
- Development app, for everything except its **[Core]** Tasks, which wait on Tasks 1 and 7 below.
- Operations, Knowledge/Evals, and Client UI design work.
- Inside this brief, five lanes touch mostly different modules and can be built concurrently:
  - **A. Sessions** (Tasks 1–6): `platform/core/` session runner, tools, policy.
  - **B. Engine** (Tasks 7–9): `work/`.
  - **C. Sources** (Tasks 10–13): `sources/`.
  - **D. State** (Task 14): `db.py`, migrations, app packages.
  - **E. Standalone Tasks** (Task 15): `work/` and `client/`.
  Lane D touches the database layer under every other lane, so it is sequenced alone (see risks). Lanes B and E both touch `work/` and are ordered, not parallel.

**Proposed Tasks**, each one PR, in order within a lane:

*Lane A: Sessions*
1. **Session profile: named Skills and `AGENTS.md`.** The Session runner starts pi with exactly the Skills the Step names (from the Standards layout) and the repository's `AGENTS.md`, nothing else from the machine. Works on the host today. It comes first because it unblocks Development's thin prompts at once.
2. **Capability broker core.** A broker process in Core serving Tools to a Session over a socket: read History, publish a domain request, create a Task, stage a Deliverable. Each call is checked against Policy's capability scope and recorded. Used first by a test Session, not yet mandatory.
3. **Trust tracking in the broker.** The broker records the lowest trust level among items a Session read, and stamps it on the Requests the Session publishes, creates or stages (§8). Depends on Task 2. The check against the app's threshold lands with Task 12.
4. **Model gateway.** A local service holding the model credentials; Sessions call it, not the provider. It records per-Session tokens and cost against the Session (feeds the Ledger). Tiers and ceilings stay deferred. It precedes the network lock.
5. **Session container.** A Podman rootless image with pi in RPC mode, the workspace mounted, Knowledge scope mounted read-only (empty until Knowledge exists), network only to broker and gateway. The runner drives pi over stdio through the container. Behind a per-task-type setting, so the host path still works.
6. **Cut over and remove the host path.** Git and GitHub operations an execute Step needs (push the branch, open or update the pull request) move behind broker Tools so the agent shell holds no credentials; Development's task types switch to containers; the host path and the "gates bind the Manager but not an agent's shell" caveat are removed. Last in the lane because it changes how every Step runs and needs a real Development Project as the trial.

*Lane B: Engine*
7. **Manifest-driven Step sequencing.** Core runs the Steps and gates the manifest declares for a task type; the app's Manager only judges what an outcome leads to (§24). Existing task types are expressed in the manifest, with Development's manifest unchanged in behaviour. Development Task 6 depends on it.
8. **Triggers held as data.** Schedule, event and on-request Triggers become rows in `core.db` with missed-fire rules, created from manifests at install and by Request, rather than rebuilt from code at startup (§9). The agent Manager's Triggers (Development Task 10) rely on it.
9. **Concurrency and prioritisation.** The Session runner enforces a configured limit; when saturated, the Task engine orders Ready work by a documented rule (decision below), and the health view shows queued work. It resolves the §23 question.

*Lane C: Sources*
10. **Reader contract and trust assignment.** A reader reports items with originator and verified flag; Sources assigns trust from Policy's one list, stores the artifact and records `ItemArrived` (§8). The GitHub reader is moved onto the contract with no change in behaviour. Per-app trust thresholds in Policy are added if not present.
11. **Reaction check and growing trust.** When a Session reaction is below the app's threshold, Policy answers *ask* and the Request is held with a Note offering *approve once* and *approve and trust this sender*. Depends on Tasks 3 and 10.
12. **Shared email reader.** The proving reader: fetch, verify sender (SPF, DKIM, DMARC), originator, forwards and attachments taking trust per §8, a sweep on schedule, manual sweep, and a sweep started from a Session through a broker Tool. Credentials held by Core, authorised through an Authorise Note. Depends on 10; the sweep Tool on 2.
13. **Hook adapter.** An authenticated webhook endpoint (Tailscale Funnel) that starts a Sources sweep (§20 seam). Last in the lane and optional; build it only when a domain needs it, to avoid exposing an endpoint for nothing.

*Lane D: State*
14. **Per-app state files.** Each app's tables and Alembic branch move to `state/<app>.db`, with a migration of existing Development and noticeboard data, backup and pre-migration copy covering every file, and the projection from the log still correct (§14). Needs the atomicity decision in the risks, and the Standards-gated CI so the migration is tested.

*Lane E: Standalone Tasks*
15. **Tasks without Projects, shown and creatable.** The client lists them; the owner can create one from the Inbox or from an Open Session's capture, through a Request to the owning app; Core's route accepts a Task with no Project. Development's own rule that Tasks need a Project is its Task 5.

**Shortcut coverage**

| Shortcut (§24, §23) | Closed by |
|---|---|
| Sessions on the host; no capability broker | 2, 3, 5, 6 |
| Minimal profile, no skills | 1 |
| Model gateway (§10, §20) | 4 |
| Polling; GitHub the only Source | 10, 12, 13 |
| Trust (§8) enforced at the reaction | 3, 11 |
| App tables in `core.db` | 14 |
| Manifest Steps checked, not driving | 7 |
| Triggers not held as data | 8 |
| Tasks may exist without a Project, not shown | 15 |
| Concurrency (§23) | 9 |

**Done when:**
- A Development Step runs in a container; its shell can reach only the workspace, the broker and the gateway, and a test Session cannot change the world except through a staged Deliverable at its gate.
- A Session reading an Unknown email and then creating a Task is held with an approve Note.
- A new email reaches an `ItemArrived` Fact with the right trust, and an app Trigger on it fires from the data table.
- Core runs a manifest's declared Steps with no sequencing code in the app.
- Each app has its own `state/<app>.db`; backup and restore cover them.
- With the limit at one, two Ready Tasks run in the documented order.
- The owner creates a Task without a Project and sees it.
- The §24 items above can be deleted from platform architecture, and the §23 concurrency question is answered.

**Risks and open questions:**
- **Execute needs git and GitHub from inside the container.** Pushing and opening pull requests via broker Tools changes the Development app's Steps and may make `execute` stage a pull request as a Deliverable (§9). Mitigation: Task 6 is a trial, and the host path remains until it passes.
- **Atomic commit across files.** History and projections commit together in one file (§14); a separate file per app breaks that. Options: History and a Fact stay in `core.db` and app projections rebuild from the log on mismatch, or a single transaction via `ATTACH`. Decide in Task 14 before building; the owner approves.
- **Podman on rob-mini.** Rootless networking, pi's RPC over stdio in a container and image updates are unproven. Mitigation: Task 5 is a spike first, behind a setting.
- **Concurrency rule.** The limit depends on rob-mini and model rate limits; the priority rule (owner-initiated first, then oldest Ready, perhaps per-app share) is the owner's decision in Task 9.
- **Invariant 2's reach.** Almost all of this is under `platform/`, so each PR is an always-ask merge. That is correct but slows the lane; the §23 narrowing is not made here.
- **Deploy risk.** Core changes restart Core with no test gate (Operations). Tasks 5, 6 and 14 especially should wait for or add a pre-flight test.
- **Hook exposure.** A public endpoint is a new attack surface; Task 13 is optional until needed.
- **Which reader first.** Email is proposed because it is shared and exercises verification. The owner can swap it for the first domain to migrate.
- **Lane contention.** Lanes D and A both touch session metadata tables. Run Task 14 between Tasks 4 and 5 or after 6, not during.

**Ordering reasoning.** Task 1 is tiny and unblocks Development; Task 7 unblocks its sequencing. The broker (2, 3) and gateway (4) precede the container (5) because the container's network permits only them. The cut-over (6) is last in its lane. Trust tracking (3) and the reader contract (10) must both exist before the reaction check (11). The state move (14) is isolated because it touches every table.

## Task 4: Roadmap brief: Operations — monitoring, ledger, backup, deploy and doctor

### Plan

1. Conform to `docs/roadmap/TEMPLATE.md` (unchanged).
2. Write `docs/roadmap/operations.md`. The brief is the single home of the content: Outcome, Scope, Depends on, Parallelism, 12 proposed Tasks in three lanes, Done when, Risks. This section does not repeat it.
3. Check it against platform architecture §14, §15, §17, §18, §20, §23 and §24, the specification's Ledger, Monitoring and Invariants 2 and 6, and the other briefs (Standards Task 3 CI, Core Tasks 4, 8 and 14), plus `deploy/`.
4. Only `docs/roadmap/operations.md` and this design document change.

Testing: a review pass. `rg` for vocabulary conflicts, check that relative links resolve, confirm every Operations item in §24 maps to a Task and every Task is one PR.

### Design

- **Three lanes.** Monitoring (1–6), backup (7–8) and deploy and recovery (9–12) are independent, so they can run in parallel.
- **Fixed code, not an agent.** Monitoring Notes, the liveness Note and the dead-man's switch need no agent, which keeps them working when agents fail (Invariant 6). The agent Manager belongs to the platform app project.
- **Order.** The measure framework comes first because every other measure plugs into it. Monitoring Notes precede the banner's removal. Automatic deploy comes last because it removes the owner's manual restart, so notice and recovery must exist first.
- **Dependencies on Core are light.** The Ledger can start from the usage already read per Session and move to the gateway later. Backup enumerates the files and works before and after the state-file move.
- **Open for the owner:** the off-site store, the check-in service, the key's home, and where the deploy gate reads green (CI status or a local run of the check).

## Task 5: Roadmap brief: Knowledge, Evals, Ratchet and Learnings

### Plan

1. Conform to `docs/roadmap/TEMPLATE.md` (unchanged).
2. Write `docs/roadmap/knowledge-evals-ratchet-learnings.md`. The brief is the single home of the content: Outcome, Scope, Depends on, Parallelism, 17 Proposed Tasks in three lanes, Done when, Risks. This section does not repeat it.
3. Check the brief against platform architecture §9, §14, §16, §19, §20, §21, §23 and §24, Development architecture §8, the specification's Evals, Ratchet and Invariants, the earlier briefs' cross-references (Core Tasks 4, 5, 8 and 14; Development Tasks 1, 2 and 12; Operations Tasks 1 and 2; Standards Task 4), and the Policy code (`has_verification_set` is the stub the coverage rule replaces).
4. Only the brief and this design document change.

Testing: a review pass. `rg` for vocabulary conflicts, check that relative links resolve, and confirm each Task is one PR with its dependencies stated.

### Design

**Staging.** Evals and the Ratchet come first (lane A), because Invariant 3 means no gate rises without cases, and every later piece produces cases or outcomes. Knowledge (lane B) is independent of lane A after the fixture format, so the two run in parallel. Learnings (lane C) comes last as it consumes outcomes (A) and proposes Knowledge changes (B); it is an ordinary app and not Core machinery (§16).

**Key decisions.**
- Outcome recording at gates (Task 4) is a separate PR from the Ratchet, so one Fact is the signal for both the Ratchet and Learnings.
- Deterministic cases come before Session cases: they run in the check script at no cost; model-graded cases run on change or on request.
- The coverage rule replaces the existing `has_verification_set` stub, so Invariant 3 is enforced in code before any gate can rise.
- Development's verification set (Task 7) is seeded from known owner corrections, then grown by Learnings.
- Measures are registered on Operations' framework and not built here; Core's mounts are used, not rebuilt.

## Task 6: Roadmap brief: Client UI — PWA, A2UI Views and Linux desktop

### Plan

1. Conform to `docs/roadmap/TEMPLATE.md` (unchanged).
2. Write `docs/roadmap/client-ui-pwa-views-linux.md`. The brief is the single home of the content: Outcome, Scope, Depends on, Parallelism, 14 proposed Tasks in three lanes plus a test harness first and an alignment Task last, Done when, Risks. This section does not repeat it.
3. Check it against platform architecture §12, §13, §20, §21, §23 and §24, the specification's Sessions, implementation-decisions §4 and §5, the other briefs' hand-offs to Client UI, and the existing `platform/ui` and `platform/core/client` (OpenAPI types and a WebSocket already exist).
4. Only that file and this design document change.

Testing: a review pass. Check that relative links resolve, every Client UI item in §24 and §20 maps to a Task or an Out line, and every Task is one PR. `rg` for vocabulary conflicts.

### Design

- **Three lanes.** Shell, transport and auth (Tasks 2–6) is independent of A2UI Views (7–10); both need only the test harness (Task 1). Sessions (11–13) follows the protocol work and Core completion.
- **Build on what exists.** The generated REST types, the WebSocket and browser notifications are already in place, so the Tasks extend them instead of starting over.
- **Order.** HTTPS over `tailscale serve` comes first in Lane A because WebAuthn and Web Push need a stable origin. Rich Note bodies come first in Lane B because they stand alone. Views replace Development's detail panels only after the renderer and read queries exist, as the proof.
- **Boundaries.** View content belongs to each app's project; this one delivers the catalog, renderer and query mechanism. Android verification belongs to the Android brief.
- **Open for the owner:** WebAuthn recovery, the read-query access rule, what steering an Attended Session means, and whether the prototype or the implementation is the reference where they differ.

## Task 7: Roadmap brief: Client UI — Android

### Plan

1. Conform to `docs/roadmap/TEMPLATE.md` (unchanged).
2. Write `docs/roadmap/client-ui-android.md`. The brief is the single home of the content: Outcome, Scope, Depends on, Parallelism, 9 proposed Tasks, Done when, Risks. This section does not repeat it.
3. Check it against platform architecture §13, §20, §23 and §24, the specification's Notes and Authorise gates, the Client UI PWA brief it depends on, and its Task numbers.
4. Only that file and this design document change.

Testing: a review pass. Check that relative links resolve, that every Android item in §13, §20 and §23 maps to a Task or an Out line, that each Task is one PR, and that cross-references to the PWA brief's Task numbers are correct. `rg` for vocabulary conflicts.

### Design

- **Verify, don't rebuild.** The PWA project builds the shell, push, WebAuthn and Views; this project proves them on Android, fixes what is Android-only, and adds phone layouts. Server-side items stay with the PWA brief.
- **Design first, in parallel.** The phone design (Task 1) and the shell criteria are documents that can start now, so layout work is not blocked on the PWA landing.
- **Order.** Design, install and tailnet setup, phone test harness, then layouts (Inbox and Notes, then Views and the console), then the device-bound checks (push, fingerprint, OAuth), and the native shell decision last because it needs evidence from use.
- **Native shell is a decision, not a build.** §20 says a shell wraps the PWA unchanged, so the project ends in a decision record; a build would be a new project.
- **Real-device checks** cannot be done by an unattended agent; the owner performs a manual checklist.
- **As built:** the brief has 9 Tasks as planned; Task 8 turns the real-device checklist into a routine the owner runs before the native shell decision.
- **Open for the owner:** whether the OAuth providers accept a tailnet redirect (otherwise a specification change on exposure), always-on VPN as the expected setup, and the passkey recovery route shared with the PWA brief.

## Task 8: Roadmap brief: Platform app and front door

### Plan

1. Conform to `docs/roadmap/TEMPLATE.md`.
2. Write `docs/roadmap/platform-app-and-front-door.md`, the single home of the content: Outcome, Scope, Depends on, Parallelism, 11 proposed Tasks, Done when, Risks.
3. Check it against platform architecture §7, §12, §15, §16, §20, §23 and §24, the specification's Managers section, the Operations and Knowledge briefs it shares a role with, and `apps/noticeboard/`.
4. Only that file and this design document change.

Testing: a review pass. Check that relative links and cross-references to other briefs' Task numbers are correct, that each Task is one PR, and that each item in the Task description (routing, Monitoring/Learnings Notes, liveness, triage, one-matter question) maps to a Task.

### Design

- **Evolve the noticeboard into the platform app.** The noticeboard is already the `front_door` app. Task 1 is a behaviour-neutral move to `apps/platform/`, so Operations has a home for its fixed-code role and the agent can be added behind a setting.
- **Fixed code and agent stay separate.** Liveness and Monitoring Notes are fixed code (Invariant 6); the agent Manager handles only owner-raised Notes, triage and arbitration. Task 8 is a test that holds the line.
- **The route directory comes from manifests.** The Session reads it and no routing table is kept elsewhere (no duplication).
- **Cut-over is gated by evals and keeps a fallback.** The forwarder remains for agent failure; the noticeboard is deleted only after a trial.
- **Triage is last among the agent work.** It reads untrusted content and so waits for Core's trust tracking. It uses the §20 seam as written.
- **The one-matter question is a decision first.** Specification says tuning follows observation, so Task 10 is a record with the owner and a build only if chosen; it sits after the first migrated domains supply cross-app evidence.
- **Order.** Shell, directory, Skill and Manager come first; the Monitoring/Learnings table (5) is independent; evals (6) precede cut-over (7).
- **Open for the owner:** who creates `apps/platform/` first, the trial length before cut-over, and the one-matter choice.
- **As built:** 11 Tasks as planned; the Parallelism cross-references to Task numbers were corrected.

## Task 9: Roadmap brief: Migrating existing robot domains

### Plan

1. Conform to `docs/roadmap/TEMPLATE.md`.
2. Read `scheduler/`, `kid-admin/` and `fitness/` `CONTEXT.md`, `robot/ARCHITECTURE.md`, `robot/drive-state-io.md`, `robot/memory.md`, `robot/logging.md` and the `.claude/skills/` and `.claude/agents/` files, so each mapping rests on what runs today. Re-read platform architecture §7, §8, §9, §11, §14, §20, §23 and §24, the specification's Apps, Sources, Policy and Knowledge sections, and the other briefs (Core completion, Knowledge/Evals/Ratchet/Learnings, Platform app, Client UI) for the Task numbers it depends on.
3. Write `docs/roadmap/migrating-existing-domains.md`, the single home of the content, with Outcome, Scope, Depends on, Parallelism, Proposed Tasks, Done when and Risks. It holds an order-and-rationale table and a per-domain mapping table (Skill/CONTEXT.md/Routine/Drive file → manifest, Trigger, Policy gate, capability, Source, Knowledge, State).
4. Change only that file and this design document.

Proposed Tasks to put in the brief (each one PR):

1. Inventory and mapping record: for each domain, its Skills, Routines, Drive files, connectors and credentials against the app contract. Includes a parity checklist (what "same behaviour" means for each brief) and the shared domain-request vocabulary entries (*a dated commitment exists*).
2. Migration harness: read-only import of Drive state into app State (`drive_client.py` as the reader), plus a shadow-run mode where the new app produces its output as a Note while the Routine still sends. Not needed again after cut-over.
3. **Pilot: scheduler app.** Manifest, Calendar Source and Tool server, Skills ported to `apps/scheduler/skills/`, Triggers (morning brief, invite check, Sunday digest), gates (add entry, accept/decline), State for `scheduler-state.json`.
4. Scheduler shadow run and cut-over: compare against the Routine, then disable the scheduler Routine entries.
5. Kid-admin app: Gmail Source (read-only, untrusted), email-scan Skill, daily brief and weekly digest Triggers, State for `kid-admin-state.json`, the Knowledge-backed school/club context.
6. Diary hand-off as a domain request to the scheduler app (replacing the orchestrator-brokered hand-off), then cut-over of kid-admin.
7. Fitness app: Hevy and Garmin as Sources with credentials held by Core, ported sync scripts as Tool servers, `fitness-log.json` into State, weekly-review and propose-week Triggers, with propose-week replies as a domain request to scheduler.
8. Fitness shadow run and cut-over.
9. Retire the orchestrator and messenger: routing handled by the platform app, owner replies by Notes, the messenger polling Routine removed, `r-messenger` and Telegram kept only as an optional push fallback if the owner decides so.
10. Memory and logging: `*-memory.md` and `memory-consolidate` replaced by Learnings, `robot-log` by the Ledger/Facts; warning digest replaced by Monitoring.
11. Decommission: delete the Routines, `.claude/agents/`, domain `CONTEXT.md` folders, `robot/` files and Drive state use; replace `robot/ARCHITECTURE.md` with a pointer to the platform documents; update `AGENTS.md` layout and README.

Testing: a review pass. Every Skill, Routine, Drive file and connector in the current system must appear in the mapping and in exactly one Task; links and cross-references to other briefs must resolve; each Task must be one PR; each cut-over must name its parity check and rollback.

### Design

- **One brief, domains in order.** The Task description asks for one project per domain but one file as output. The brief is a single project whose Tasks are grouped by domain, and the overview may split it into lanes. Domains share a harness, vocabulary and the final decommission, so a single file avoids duplicating them.
- **Scheduler is the pilot.** It is the simplest and most visible: one Google connector, four Skills, daily value. It proves the whole contract end to end: a Calendar Source, a Tool server, scheduled Triggers, a gate with Autonomy (act and report for invites, propose for events), app State, Notes replacing messenger sends, and shadow-run parity. Kid-admin follows because it adds untrusted Gmail content and the first cross-app domain request, which needs the scheduler to exist. Fitness is last: it is independent of the others except for scheduling, and it depends on credentialed non-Google Sources and Tool servers, which are least certain in Core.
- **Behaviour first, tidying later.** Each domain is ported with its current behaviour and message formats. `CONTEXT.md` splits by kind: preferences, rules and templates become Knowledge or the app's Skills; durable facts under `Learned` become Knowledge; the rest is State. No redesign during the move, so parity can be checked.
- **Orchestrator and messenger are replaced, not ported.** Routing is the platform app's role, owner conversation is Notes in the client, and the orchestrator's brokered hand-offs become domain requests. The §22 stance against chat channels as the owner's surface makes Telegram an optional push route, left to the owner.
- **State moves by import, then Drive is read-only.** One-time import by the harness, with the Drive file kept as a rollback until decommission. App tables live in `core.db` per §24.
- **Cut-over by shadow run.** The app's output arrives as a Note while the Routine still sends; the owner switches a domain over after a run of agreement. The Routine is disabled, not deleted, until decommission.
- **Known platform bug disappears.** The Routine subagent-MCP problem in `robot/ARCHITECTURE.md` is a reason for the move: Sessions inherit Tools through the broker, not through Routine config. The brief records this and does not carry the workaround across.
- **Depends on** Standards/Skills (Skill layout, manifests), Core completion (Sources, Triggers as data, Sessions in containers and the capability broker, gates), Knowledge and Learnings, Operations (Monitoring, Ledger, backup) and the platform app, plus the Client UI for Notes and approvals. Development is needed for the ratchet over migrated apps. Fitness and kid-admin cannot go live before Sources trust tracking exists.
- **Open for the owner:** whether the migration waits for the Android client, who approves the pilot cut-over trial length, whether Telegram stays as a fallback push, what to do with `whatsapp.md` and `whatsapp-skill/` (proposed: delete), and whether the Hevy/Garmin unofficial APIs stay.

### As built

- Written as `docs/roadmap/migrating-existing-domains.md` with the eleven Tasks as planned, plus a "Recommended order" table and per-domain mapping tables (scheduler, kid-admin, fitness, robot-level).
- Departure: State lands in `state/<app>.db`, not `core.db` as the Design above says, because the Core completion brief (its Task 14) moves app tables there first, and the migration depends on it.
- Also mapped: the `evals/` folders under `kid-admin-email-scan` and `r-messenger` (the first moves to the app's eval cases), `.claude/hooks/session-start.sh`, `requirements.txt` and `whapi-messages-list-bug.md`.
- Added dependency: Web Push (Client UI Task 6) before the morning brief is cut over, and off-site backup (Operations Tasks 7–8) before any domain goes live.

## Task 10: Roadmap overview: sequencing, dependencies and parallel lanes

### Plan

1. Re-read the nine briefs in `docs/roadmap/` against each other (Depends on, Can run in parallel with, Task numbers, risks) and list every overlap and inconsistency. Known ones are in Design below.
2. Edit the briefs to remove each inconsistency, one fact in one place. Touch only the line concerned, and keep Task numbers stable so cross-references still hold.
3. Write `docs/roadmap/README.md` in this order:
   - **Purpose and how to read the roadmap.** What the briefs are, that they are proposals, and how to turn one into a Project.
   - **Ordered projects.** A table: number, project (linked to its brief), one-line outcome, depends on, and lane.
   - **Dependency graph.** A mermaid `flowchart` at project level, with the Task-level hard edges (for example Core 8 → Platform 4) listed in a table under it.
   - **Parallel lanes.** Phases and lanes, with the review and rob-mini constraints stated as numbers (see Design).
   - **Milestones.** Five or six points where robot is meaningfully better, each with the Tasks that complete it and what the owner will notice.
   - **Context documents to update.** A table, per project, of the `context/` sections that change when it lands (`platform-architecture.md` §24 items to delete, §23 questions answered, the specification's open questions, Development docs, `robot/ARCHITECTURE.md`, `AGENTS.md`).
   - **Cross-cutting risks.**
   - **Decisions for the owner.** One consolidated list, each with the proposed answer and the project and Task that needs it first.
4. Check, by script and by reading:
   - every relative link in the README resolves;
   - the Task numbers it cites exist in the target brief;
   - every brief appears exactly once in the table and the graph;
   - the mermaid parses (render it with `mmdc` if installed, otherwise read it carefully);
   - each Open question that the README consolidates still appears in its brief, linked and not copied;
   - no brief still contradicts the README (grep for the reconciled items).
5. Commit and push. Run `platform/check` if it covers docs. No code changes.

### Design

**Project order.** Nine projects, numbered in the order they are proposed to start. "Start" is not "finish": later projects begin as soon as their named Tasks land.

| # | Project | Phase |
|---|---|---|
| 1 | Standards and Skills foundation | 0 |
| 2 | Core completion | 1 |
| 3 | Development app to target state | 1 |
| 4 | Operations | 1 |
| 5 | Client UI: PWA, A2UI Views and Linux desktop | 2 |
| 6 | Knowledge, Evals, Ratchet and Learnings | 2 |
| 7 | Platform app and front door | 3 |
| 8 | Client UI: Android | 3 |
| 9 | Migrating existing robot domains | 4 |

The order follows the goal: standards and Skills, then Core and Development, then the UI, operations and learning, then migration. Operations sits in phase 1 and not later because backup and the deploy gate guard every project after it, and because the migration cannot go live without them. The brief itself says it needs nothing from Development.

**Parallel lanes and capacity.** The binding constraints are the owner's review (every platform PR is always-ask under Invariant 2, so review time is the real limit) and rob-mini's Session concurrency (Core Task 9 sets it; until then Sessions run on the host). The README states a working assumption for the owner to correct: **at most two projects in build at once, and at most one touching `platform/core/` heavily.** Proposed shape:
- **Phase 0:** Standards alone. Its Tasks 1–4 are small. Design Tasks for Projects 2 and 4 may overlap with it.
- **Phase 1:** three lanes. Lane Core (Project 2, with its five internal lanes serialised by the review rate, Lane D State alone); lane Development (Project 3, everything except **[Core]** Tasks); lane Operations (Project 4, its monitoring, backup and deploy lanes in turn). Core is the busiest in `platform/core/`, so Operations Tasks avoid the week of Core's state-file move (Core Task 14). Of the three, only two build at a time, which one pairing is the owner's choice (see Decisions).
- **Phase 2:** PWA (Project 5) lanes A and B start once the harness lands, and its Lane C waits for Core's Session Tasks. Evals and Ratchet (Project 6 Lane A) can start in phase 1 beside Development, because they use today's gates; Knowledge (Lane B) is documents first.
- **Phase 3:** Platform app (Project 7) needs Core Task 8 for its agent parts, but its Tasks 1–2 can go in phase 1. Android (Project 8) follows the PWA's Tasks 2, 5 and 6 and its design Tasks start any time.
- **Phase 4:** Migration (Project 9). Its design and harness (Tasks 1–2) can start early, since they only read Drive. The pilot waits for the named Core, Operations, Knowledge and push Tasks.

I will draw the graph and a Task-level hard-edge table: Standards 4 → Core 1 → Development 11; Core 7 → Development 6; Core 8 → Platform 4, Learnings 13, Migration 3; Core 5 → Knowledge 10; Core 3 and 10 → Core 11 → Migration 5; Operations 1–2 → Platform 5, Knowledge 17; Operations 7–8 → Migration go-live; PWA 5 and 6 → Android 6; PWA 6 → Migration 4; Knowledge 6 and Platform 3, 5 → Platform 7.

**Milestones.** Where robot is better, in the owner's terms:
1. *Process.* Development runs from Step Skills with a PR gate, and UI changes carry screenshots (Standards done).
2. *Safe to leave alone.* A dead or stuck platform is noticed and a restore is proven (Operations Lanes B and C, Tasks 7–10).
3. *Gates bind.* Agent Sessions run in containers with the broker (Core Lane A done).
4. *Full Development process.* Design, plan, execute and validate at every layer, with flags (Development Tasks 1–7).
5. *Phone and desktop.* The installed PWA with push and fingerprint (PWA Tasks 2, 5, 6), then Android checked.
6. *It learns.* Eval-backed gates ratchet and Learnings proposes (Knowledge Lane A, Task 13 onwards).
7. *One door.* Owner Notes are understood and routed (Platform Task 7).
8. *Domains moved.* The Routines are gone (Migration Task 11).

**Reconciliations to make in the briefs.** Found on reading; each is one edit and is recorded in the README's change list:
- *Thin prompts and the Session profile are claimed three times* (Standards 11, Core 1, Development 11). Make it one: Core 1 builds the profile, Development 11 wires and cuts the prompts, and Standards 11 becomes the prompt text only, or is dropped and its Task numbers renumbered. Prefer to keep Standards' Task numbers and mark Task 11 as "moved to Development 11".
- *Playwright is owned twice* (Standards 12 and PWA 1), and Standards leaves "Playwright's home" open. Decide: the harness and fixture-app wiring belong to PWA Task 1 under `platform/ui`; Standards 12 keeps the pull-request Skill pattern and the screenshot storage convention. Standards 12 then depends on PWA 1 or on a minimal harness; resolve the cycle by letting Standards 12 add the minimal harness and PWA 1 extend it.
- *The domain-request vocabulary in `apps/shared/`* is named by the Platform brief as coming from Development, but no Development Task builds it, and Migration Task 1 says it adds entries to the specification. Assign: Development adds a small Task (or extends Task 8) to create `apps/shared/` and the vocabulary file, Migration adds entries to it. If the owner prefers, give it to Platform Task 2.
- *Who creates `apps/platform/`.* Operations Task 2 and Platform Task 1. Decide: Platform Tasks 1–2 land first in phase 1, and Operations Task 2 builds on it. Edit both briefs and the Platform risk.
- *Platform's depends on Development* is for `apps/shared/` and the Task path, but Operations says nothing is needed from Development. Not a conflict; the README records both.
- *Knowledge Task 12 and Open Sessions.* It uses the capture path from PWA Task 13; add the dependency to the Knowledge brief.
- *Fixed-code Manager role* appears in Operations and Platform with the same split; keep, and add a cross-link to each so one brief states it.
- *Task numbering cross-checks.* Verify each cited Task number against its target (the Migration brief cites many); fix any off-by-one.
- *Invariant 2 reach.* Development 12 and Knowledge's risk both need the owner's pin decision, which also constrains Platform 4 and 9. Record it once in the README as a decision made before Core's phase starts, and leave a link in each brief.

**Cross-cutting risks for the README:** owner review capacity as the limit; rob-mini load (Sessions, Podman, CI, Playwright together); Core is the hub, so a slip there stalls Development 6 and 11, Platform, Knowledge and Migration (with the fallbacks each brief names); the Podman choice being unproven; the always-ask merges on platform code; the review trial times for migration; accumulated decisions (below); personal data in Knowledge and the backup key; dependence on unofficial APIs; and drift between Skills written before their Steps exist.

**Decisions for the owner.** Collected from the briefs, each with a proposed answer, ordered by when it is first needed:
1. The `apps/` pin (Development 12), before Core Lane A.
2. CI host and the Playwright home (Standards 3 and 12).
3. The `AGENTS.md` and `CLAUDE.md` symlink (Standards 1).
4. Concurrency priority and limit (Core 9) and Podman.
5. Atomicity across per-app state files (Core 14).
6. Off-site store, backup key location and the check-in service (Operations).
7. Branch per Project (Development 13).
8. Who creates `apps/platform/`, the trial length for the front door, and one matter versus several Notes (Platform).
9. Whether the migration waits for Android, the trial lengths, Telegram and WhatsApp removal, and the Hevy and Garmin APIs (Migration).
10. Where Knowledge's checkout lives and its remote (Knowledge).

**Context documents to update, per project** (a table in the README; it names sections and does not restate them). In outline:
- Standards: `AGENTS.md`, root README, platform architecture §13 link, Development implementation-decisions §1–5.
- Core: platform architecture §24 and §23 (concurrency, per-app files), §8, §9, §10, §14, §20.
- Development: Development architecture §2, §3, §6, §7 and §10; §24 items; specification Tasks and Projects wording on standalone Tasks.
- Operations: §14, §15, §17, §18, §24 banner/deploy/backups; specification open questions on cost.
- PWA and Android: §13 and `design/desktop-ui.html` gaps; §24 client items; the native-shell decision record.
- Knowledge: specification's Knowledge, Evals and Ratchet sections, §20, §24 (`has_verification_set`), Development decisions on evals.
- Platform: §7, §12, §23 (one matter), §24 front door, and the `apps/noticeboard/` references.
- Migration: `robot/ARCHITECTURE.md` (replaced by a pointer), `AGENTS.md` layout, README, and every mention of the orchestrator, `r-messenger` and Drive state.
The rule: each project's last Task updates its rows, which makes the context update part of that project's done-when and not a separate Task, avoiding a dangling update. The Cleanup Task (Task 11 here, for this Project's own documents) is separate.

**Scope limits.** Only `docs/roadmap/README.md`, small edits to the briefs, and this document change. No code, no Project is created, and no brief is rewritten.

### As built

- `docs/roadmap/README.md` written in the planned order, plus a "Reconciliations made in the briefs" table.
- Reconciliations as designed, with these choices: Standards 11 is marked moved to Development 11 (numbers kept); Standards 12 adds a minimal Playwright harness under `platform/ui` and PWA 1 extends it; the `apps/shared/` vocabulary became new Development Task 14 (numbered last so earlier numbers hold); Platform 1 creates `apps/platform/` before Operations 2; Knowledge 12 now depends on PWA 13; Operations/Platform cross-linked; Invariant 2 reach is Decision 1.
- Departures: the owner decisions list has twelve entries (passkey recovery and the capacity assumptions were added); `mmdc` is not installed, so the mermaid was checked by reading; no off-by-one Task citations were found.
