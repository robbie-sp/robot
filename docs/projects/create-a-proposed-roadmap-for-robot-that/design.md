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

1. Confirm `docs/roadmap/TEMPLATE.md` exists (it does, from Task 1) and conform to it. Do not change it.
2. Write `docs/roadmap/development-app.md` from the template, with the content set out under Design, in the vocabulary of `context/specification.md`, `context/platform-architecture.md` and `context/development/*`.
3. Check the brief against its sources:
   - Every shortcut in the "Development short of its architecture" bullet of platform architecture §24 is closed by a named Task, and so are the §24 items on manifest-driven Steps, `apps/` merges and the fixed-code Manager.
   - Development architecture §2 (Steps and gates), §3 (Manager), §6 (stacked Tasks), §7 (Notes) and §10 (open questions) are each covered.
   - Each Task is PR-sized and ordered, and each says whether it needs Core work.
   - Work that belongs to the Standards brief is not repeated; the brief refers to it by name.
   - No conflicting vocabulary (Step, not "workflow"; Session, not "agent session").
4. Commit and push. Only `docs/roadmap/development-app.md` and this design document change.

Testing: a review pass, since the deliverable is a document. Use `rg` for vocabulary conflicts, check that relative links resolve, and confirm that the diff touches only the two files above.

### Design

**Shape.** One brief, high level, with no implementation steps. It carries the shortcut-to-Task mapping so the owner can see that each shortcut is closed. Core work is marked **[Core]** with the Core brief it depends on (sessions, sources and state: Task 3; Platform app and front door: Task 8).

**Current state it starts from** (platform architecture §24, checked against `apps/development/`):
- The manifest lists `project_steps: [plan]`, and `build` has Steps `plan, execute, validate` with one gate on the plan.
- The Manager is fixed code in `development/manager/`, and it decides the sequence.
- Outcomes carry no flags, and check results are not read.
- Tasks do not stack.
- Notes render plain markdown.
- Sessions load no Skills.
- `apps/` merges go through `merge_pr`.
- Tasks may exist without a Project.

**Proposed brief content.**

*Outcome.* The owner states a goal and Development carries it through every layer in the target process: Project design, Project plan, then per Task design, plan, execute, validate and merge, then Project validate and Cleanup. Each layer stops at its own gate, and the owner reviews documents as rendered Notes. A Manager agent judges what each outcome, flag, check result and pull-request item leads to. Tasks stack so work does not wait on review. The owner reviews at the Project level once the branch-per-Project question is decided.

*Scope, in:* the §24 "Development short of its architecture" items, plus manifest-driven sequencing and the `apps/` merge pin.
- The Steps Project design, Task design and Project validate, and their gates `accept_project_design`, `accept_task_design` and `accept_project`.
- The manifest declaring the Step sequence and gates, with Core running it.
- The outcome schema with flags, the stop, and the verdict.
- Check results read from the GitHub channel.
- Stacked Tasks.
- Working folder layout: a separate document per Project design, Task design and Task plan, replacing the single `design.md`.
- Notes that render the document, diagrams and screenshots.
- A merge Note that carries the validate report.
- The agent Manager: its instructions, its Triggers on Facts, and fixed-code Note raising.
- Sessions loading Development's Skills, with the thin prompts.
- The decision on a branch per Project.
- The decision on `apps/` merges.

*Scope, out:*
- The Skills themselves, the thin-prompt text and the check script are the Standards brief. This brief wires them into Sessions.
- The Session profile, the container, the capability broker and the Skills restriction are the Core brief.
- Rendering of A2UI Views, and how the Note's rich body is drawn, are the Client UI briefs. This brief defines the content only.
- Evals for Development's gates and the ratchet are the Knowledge, Evals, Ratchet and Learnings brief.
- Absorbing flags automatically is deferred (platform architecture §7).
- Deploy gating is Operations.
- Migration of domains is its own brief.

*Depends on:*
- Standards and Skills foundation. The Step Skills must exist before Steps are wired to them. The Skill layout and the thin prompts are its Tasks 4, 9, 10 and 11.
- Core completion, for two items only: a Session loading exactly the named Skills, and Core running manifest-declared sequences. Those two Tasks are marked and held until the Core brief lands them. The rest can start on today's Core.

*Can run in parallel with:* the Core brief for everything not marked **[Core]**; Operations; Knowledge/Evals (its cases are written against Development's gates as they appear); the Client UI briefs (the Note body format is agreed first, in Task 8 below). The Development Tasks touch `apps/development/` mostly, so they do not conflict with Core work in `platform/`, except the **[Core]** Tasks.

*Proposed Tasks* (each one PR), in order:
1. **Outcome schema: flags, stop and verdict.** A typed outcome with `flags` (what, why it matters, suggestion), `stop`, and the validate verdict with findings. Core's outcome reader stays untouched if it can take the app's schema; otherwise **[Core]**. Every flag becomes a Note for now (specification §6). This lands first because later Steps report through it.
2. **Check results and pull-request items read.** The GitHub reader emits check results (pass, fail, conflict) as Facts, as well as comments, reviews, merges and closes. The Manager sends each failing check back to execute with the items to answer. The check output is passed into the execute context. Sources lives in Core; this only extends Development's reader (architecture §6).
3. **Working folder layout.** Decide the layout (architecture §9): `docs/projects/<slug>/` with `design.md`, `tasks/<n>/design.md` and `plan.md`, visuals beside them. Update the context assembly, and migrate the single `design.md` convention, so that Steps still running mid-migration find their documents. Project design versioning while awaiting its gate is decided here.
4. **Task design Step and gate.** Add the Step and `accept_task_design` to the `build` Task type, ahead of Task plan, with the Step Skill `task-design`. Feedback at the gate repeats the Step. This needs the manifest to declare the order; until Task 6 the Manager sequences it.
5. **Project design Step and gate.** Add `accept_project_design` with the Skill `project-design`. A Project starting from a captured design still runs it (architecture §2). A changed design triggers a Project plan Step. Tasks may no longer exist without a Project in Development.
6. **[Core] Manifest-driven Step sequencing.** Core runs the manifest's declared Steps and gates; the Manager only judges what the outcomes lead to. Needs the Core brief's engine work (§24 "Manifest Steps are checked, not driving"). Development's side is the manifest and removing the sequencing code from its Manager.
7. **Project validate Step, `accept_project` and Cleanup.** The Manager recognises when the last build Task is done and no flag is open, and starts Project validate (the `validate` Skill in whole-Project mode). On acceptance, the Cleanup Task runs. A Project with an unanswered flag is not validated.
8. **Notes with rendered documents.** A Review Note carries the document with diagrams, images and mockups rendered; a merge Note carries the description, screenshots, validate report and diff link (architecture §7). Defines the Note body content so the Client UI can draw it; the drawing belongs to its brief. Screenshot storage is decided here with the Standards Playwright convention.
9. **Stacked Tasks.** The next build Task starts on a branch built on the previous one. When the base merges, the Task above is rebased; a conflict goes to execute. When a Task beneath is abandoned, the Manager decides for each Task above: rebase, re-plan or abandon. Uses the pull-request management Skill from Standards.
10. **Agent Manager.** Replace fixed-code judgement with a Manager Session that is started by Triggers on Facts: Step ended, verdict, flag, gate answered, pull-request item arrived, Project quiet. The instructions live in `apps/development/`. Note raising for a held Request stays fixed code. It uses the Core Session profile; it comes after Tasks 1–9 so that it learns the full set of outcomes. The old code stays as a fallback until the owner accepts a first Project run. Needs Triggers as data, from the **[Core]** brief, or declares them in the manifest as today.
11. **[Core] Sessions load Development's Skills; prompts go thin.** Wire the Skill layout from Standards into Step Sessions through Core's Session profile (Skills plus the repository's `AGENTS.md`, nothing else from the machine), and cut the prompts to framing. This closes the Skills item of §24. It follows Standards Task 11 if the Core change has not arrived by then.
12. **`apps/` merge pin.** Decide whether an app's manifest Policy, capabilities and Manager changes are pinned always-ask, as architecture §19 (Invariant 2) and §11 require, and implement it. Core derives the gate from the changed files, so this is **[Core]** and small. The decision is the owner's: see the risks.
13. **Branch per Project (decision, then build).** An owner decision first, recorded in the design (architecture §10). If accepted: Task pull requests merge into a Project branch under a gate that can ratchet, and one Project pull request reaches the base at the pinned gate. Execute, stacked Tasks and Cleanup then target the Project branch. This is last because it changes where everything merges. If declined, the Task is removed and Invariant 2's reach (platform §23) is left to Core.

*Done when:*
- A new Project runs from an owner's goal through Project design, plan, per-Task design, plan, execute, validate and merge to Project validate and Cleanup, with an owner gate at each layer and no manual sequencing.
- A Step's outcome with a flag becomes a Note, and a Project with an open flag cannot reach Project validate.
- A failing check or a review comment reaches the next execute Step as input.
- Two Tasks stack, the lower merges, and the upper is rebased automatically.
- The owner reads a design as a rendered Note, and a merge Note shows screenshots and the validate report.
- Development's Sessions load only its Skills; the prompts name a Step Skill and carry no procedure.
- The Manager is an agent, with the old logic gone.
- The §24 "Development short of its architecture" and "Manifest Steps" items can be deleted from platform architecture, as can the `apps/` merge item once pinned. Architecture §10's first question is answered and removed.

*Risks and open questions:*
- **Core dependency.** Tasks 6, 11 and 12 and parts of 1 and 10 need Core work. If the Core brief is late, they slip, and the rest can still proceed. The overview should order the Core Tasks they need early.
- **Migration mid-flight.** Changing the working folder layout and the Steps while Projects are running, including this one, could strand documents. Mitigation: Task 3 reads both layouts for one release.
- **Agent Manager risk.** Judgement by an agent can loop (execute, fail, execute) or drop a flag. Mitigation: keep the retry limits and `on_failure` in the manifest as code, keep the fixed-code fallback, and cover its decisions with eval cases from the Evals brief.
- **Cost and latency.** Two more Steps per Task and a Manager Session per Fact raise spend. Monitoring and the Ledger from Operations should measure this. The Manager should start only on Facts that need judgement.
- **Branch per Project.** It trades a long-lived branch and a large final review for owner attention. It may be better to defer until Projects show the Task-by-Task review is the bottleneck. Owner decides before Task 13.
- **`apps/` pin.** Pinning every `apps/` change would make Skill and prompt tweaks always-ask and block the ratchet for Development itself (§19, §23). Narrow to manifest Policy, capabilities and Manager changes. Owner decides in Task 12.
- **Stacked rebases.** Conflicts across stacked Tasks may need more than an execute Step. Mitigation: start with a depth of two.
- **Screenshots.** Where they are stored and how Notes link to them depends on the Standards Playwright convention and the Client UI.
