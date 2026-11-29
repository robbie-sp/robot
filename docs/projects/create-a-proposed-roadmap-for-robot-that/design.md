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
